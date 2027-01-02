# Tiến độ engine v2

Điểm vào duy nhất khi tiếp tục. Mở phiên mới (người hay agent bất kỳ): đọc file này, làm **Bước tiếp theo**.

**Người đã gõ trọn một việc thật bằng `v2.0.0.dev13`, tới `done` (2026-12-29, SP10a Task 8).** Bản ghi, số đo và tám chỗ vướng: `docs/trial/demo/2026-12-29-SP10a-nguoi-go-that.md`. **SP10a đã đóng (D-242).** Vướng 1–4, 7, 8 đã sửa, vào `dev14` (D-243); còn vướng 5 (điểm 6 của D-225) và vướng 6. Mục **Bước tiếp theo** dưới đây viết trước buổi đó.

## Bước tiếp theo

**SP27, tự bump version và phát hành sau khi merge vào `main`: mã xong, đã rà và sửa (2027-01-02, D-268, D-269, D-270).** Plan: `docs/plans/SP27-auto-release-main.md`, nhánh `spec/auto-release-after-merge`. **Người cần làm:** merge PR #139 và phát hành `dev16`; PR của SP27 mở sau đó.

**Nhánh chính nay là `main` (2026-12-31, D-266).** `main` là nhánh `v2` cũ; v1 ở nhánh `archived`. Chỗ nào dưới đây, trong `docs/` hay hồ sơ việc cũ còn ghi nhánh `v2` thì đọc là `main`.

**`v2.0.0.dev16`: đã nhân bản, chờ người (2027-01-01, D-267).** So với `dev15` chỉ thêm bản sửa `aw sync` trước `implement` (SP26, D-265). sha ghim `e6ecad46…`, dựng hai lần trùng nhau; đã thử cài mới và lên bản từ `dev15`, kể cả việc đang ở `require` và việc đã kẹt sẵn. **Người cần làm:** merge PR nhân bản, tạo Release, duyệt lời khai (`docs/viec-can-nguoi.md`, việc 22). Đừng sửa `src/` hay `interface/` trên `main` trước khi có thẻ: sha đổi thì phải ghim lại. **Agent tiếp tục:** sau khi phát hành thì tải `dev16` về so sha và cài thử.

**`v2.0.0.dev15`: đã phát hành (`f8372b0b`, 2026-12-31, D-261, D-262).** sha trên Release trùng dòng ghim, đã tải về cài thử ở một repo trống. Có SP25, SP10b, SP10c, SP10d (PR #135). sha ghim `51db1bf6…`, dựng hai lần trùng nhau; đã thử cài mới và lên bản từ `dev14`, kể cả khi việc đang dở. Lời khai đã duyệt (`9efdf4f1`). **Người cần làm:** gõ thử một việc thật (việc 23, 24, 26, 27, 28). Thay đổi `src/` hay `interface/` từ đây vào `dev16`. **Lỗi có sẵn thấy khi thử, sửa ở `dev16`:** `aw sync` ở một việc chưa tới `implement` thì việc kẹt ở `INV-017` (D-261).

**`v2.0.0.dev14`: đã phát hành (`478652b4`, 2026-12-31, D-244, D-260).** sha trên Release trùng dòng ghim, đã tải về cài thử ở một repo trống. Có giảm giá `aw sync` (SP17, D-241) và sáu chỗ vướng (D-243). sha ghim `5bee71d7…`, dựng hai lần trùng nhau; đã thử cài mới và lên bản khi việc đang dở. Lời khai cho bản này chưa duyệt; người duyệt một lần khi lên `dev15`. PR #135 của nhánh `claude/zealous-keller-48ix1e` đã merge (`5594d7b4`), vào `dev15`. **Vướng 5 (đẩy nhánh, mở PR):** spec SP25 đã duyệt (D-246). **Năm plan đã duyệt, gồm câu chữ `interface/` (D-248), làm theo thứ tự:** `docs/plans/SP25-day-nhanh-mo-pr.md` (**mã xong ở nhánh `claude/zealous-keller-48ix1e`, D-249, D-250; PR vào `v2` đã mở**), `docs/plans/SP10c-luat.md` (**mã xong, đã rà và sửa, cùng nhánh đó, D-251, D-252; chờ người xem ba màn hình và gõ thử**), `docs/plans/SP10d-merge-va-mot-phien.md` (**phần A, gõ mã là merge: mã xong, cùng nhánh đó, D-253, phần B, một phiên cho nhiều việc: mã xong, D-257, D-258; cả hai phần đã rà và sửa; chờ người gõ một việc thật, Task 7**), `docs/plans/SP10b-chi-dao.md` (**nói thêm giữa chừng, hỏi trước khi viết: mã xong, đã rà và sửa, cùng nhánh đó, D-254, D-255, D-256; chờ người xem ba màn hình và gõ thử**), `docs/plans/SP18-duong-nhe.md` (**đóng, D-259:** luật đã đưa việc nhỏ về hai lần dừng). 

**`v2.0.0.dev13`: đã phát hành (`6163b1cc`, 2026-12-29, D-239, D-240); lời khai đã duyệt (`4a90b467`); người đã gõ trọn một việc thật (D-242).** Đã kiểm: workflow `release` xanh, sha trên Release trùng dòng ghim; tải về một repo trống thì `init`, wrapper tự tải, `/aw` trong `claude` thật và `aw log export` đều chạy. Bản này có log chẩn đoán (SP11) và mười ba mục cải tiến (D-227 tới D-238, đã merge vào `v2` ở `f8afbe15`). sha `60969a09…` (ghim ở D-240), dựng hai lần trùng nhau. Việc thật và log của nó đã xong ở buổi 2026-12-29 (SP10a Task 8). Thay đổi `src/` hay `interface/` sau thẻ thì vào `dev14`. Lệnh cụ thể: `docs/viec-can-nguoi.md`. **Agent tiếp tục:** không còn mục nào làm được mà không cần người; người chọn SP18 thì viết plan cho spec đó. Đã xong mã: `aw stats` (SP12), gỡ ba chỗ kẹt (SP13), `aw gate` cho PR (SP14), đột biến (SP15), bộ đề đo agent chấm (SP16), tìm yêu cầu mâu thuẫn (SP19), `aw lessons` (SP20), trường `Property` (SP21), `aw spec` (SP23), `AW_NOTIFY`, plugin để cài và `aw adapter text` (SP24). Đã đo và đề xuất chưa làm: task song song (SP22). Đã làm, vào `dev14`: giảm giá `aw sync` (SP17, D-241). Chỉ có nháp: đường nhẹ (SP18). Đã thử với `claude` thật: `/aw`, và lệnh chấm khi mất mạng (D-240). Chưa thử thật: `claude` hết hạn mức, công cụ đột biến, `AW_NOTIFY`, plugin. `aw-gate` đã chạy xanh ở PR #131, nhưng đó không phải nhánh `aw/…`; chưa PR nào của một việc đi qua cổng.

**Mục cải tiến chưa xong (danh sách 13 mục, 2026-12-29).** Mục 1, 2, 9, 10, 12 xong, đã merge.

| Mục | Đã có | Còn thiếu | Chờ ai |
|---|---|---|---|
| 3. Giảm giá `aw sync` | mã nấc 1 và 2, hướng dẫn (SP17 §8, D-241), đã phát hành (`dev14`) | không | — |
| 4. Đường nhẹ cho việc nhỏ | spec nháp SP18, test đo giá hiện nay; spec và plan đã duyệt (D-248) | không: đo lại thì luật của SP10c đã đưa về hai lần dừng, SP18 đóng (D-259) | người xem lại nếu muốn mở |
| 5. Cổng PR | `aw gate`, `tools/ci/aw-gate.yml`; đã phát hành (`dev13`), workflow đã có ở repo này | đặt `aw-gate` là mục bắt buộc trong ruleset của `main` (sau SP27 phải cho bot đi qua trước, D-270), thử trên PR của một việc `aw/…` | người, quản trị repo |
| 6. Đo test bằng đột biến | mã, hướng dẫn | duyệt câu luật cho `CAP-verify-13` (SP15 §6), thử với công cụ thật | người |
| 7. Đo agent chấm | bộ đề 20 ca, công cụ đo | chạy thật lần đầu (tốn hạn mức Claude); chưa có ca cho `verify`, `operate` | người cho phép |
| 8. Yêu cầu mâu thuẫn, mơ hồ | mã, hai ca trong bộ đề | đo với agent thật, rồi quyết câu luật cho `CAP-require-02` (SP19 §6) | người |
| 11. Task song song | công cụ đo `tools/waves.py`, bản nháp | đề xuất chưa làm: bớt nhiều nhất 5% thời gian ở năm việc cũ (SP22 §4) | người đồng ý hay không |
| 13. Báo ra ngoài, plugin, agent khác | mã, trang hướng dẫn, `tools/plugin.py` | phát hành plugin, thử cài trong Claude Code thật, thử `AW_NOTIFY` thật và một agent khác | người |

**Sáu chỗ vướng của buổi người gõ thật (1, 2, 3, 4, 7, 8): đã sửa, vào `dev14` (2026-12-29, D-243).** `Proof` viết bằng câu văn bị chặn ngay ở `breakdown`; `Proof` lạ ở `implement` không còn chờ người; tên test có dấu phẩy đọc đúng; `done` nói còn việc gì; hai trang hướng dẫn thêm khoá SSH, cách gõ `/aw`, chữ của Claude Code. **Còn mở:** vướng 5 (đẩy và mở PR ngay trong phiên: phải chốt thiết kế với người trước) và vướng 6 (phải mở phiên khác: chờ thêm bằng chứng). **Người cần làm:** xem các chỗ “agent tự quyết” ở D-243.

**`v2.0.0.dev12`: người chỉ gõ lệnh `/aw…` trong phiên (D-225, 2026-12-28).** Nhánh `docs/sp10-nguoi-quan-ly` và `fix/sp10a-guard-phien-cham` đã gộp vào `v2`; mười bốn điểm nghẽn đã sửa (danh sách ở D-225). **Đã phát hành** (thẻ ở `df8bc5b4`, prerelease, sha `2ecf386c…` trùng dòng ghim; tải về một repo trống: sha khớp, `init`, wrapper tự tải, `/aw` trong `claude` thật trả lời). **Người cần làm, theo thứ tự:** (1) **xong 2026-12-29:** đã duyệt lời khai của repo này trên `v2` (`a5290832`, phần `head`; không còn phần nào chờ duyệt), mở được việc engine kế; (2) **xong 2026-12-29:** gõ một việc thật tới `done` bằng `dev13`, SP10a đã đóng (D-242); (3) bốn điểm còn lại: 6 (đẩy, mở PR) là SP25, mã đã xong; 6 (merge bằng mã) và 13 (một phiên) là SP10d; 14 (đổi ý, tạm dừng, huỷ) là SP10b; 7 (engine tự sửa lỗi nào của báo cáo) chưa có spec; (4) chọn có đánh dấu prerelease cho `v2.0.0.dev11` không — làm thì nhãn "Latest" chuyển sang `2026.10.36` (v1).

**Rà cả engine `v2.0.0.dev12` (2026-12-29, agent rà, bơm lỗi vào đúng `.pyz` đã phát hành):** khả quan để **thí điểm** (một người, repo nhỏ hay vừa, Linux, Claude Code), **chưa** đủ cho nhóm dùng hằng ngày. Kiểm: unit 3449 đạt, 2 bỏ qua; e2e và trang hướng dẫn 85 đạt; mypy sạch; dựng lại trùng sha `2ecf386c…`. Mạnh: `kill -9` giữa `aw next` thì cây vẫn sạch và chạy tiếp được; trạng thái nằm hết trong file và git; repo 10.000 file: `aw next` lặp lại 1,8 giây, guard 0,6 giây. Yếu: 10 việc đã tới `done` thì 9 việc là sửa chính engine, chưa việc nào người gõ trọn vòng; trung vị mỗi việc 26 dấu của người, 16 lượt chấm, 2 vòng rà; bộ quét secret báo nhầm `secretName: …`, `tokenUrl: https://…`.

Chỗ có thể kẹt (đã tái hiện; **2, 3, 4 đã sửa**, có từ `dev13`, D-228; 5, 6 có trang hướng dẫn gỡ tay; 1 đã giảm giá ở SP17, D-241; 7 chưa sửa):

1. Nhánh đích có commit mới, dù không liên quan, khi việc chờ merge: `aw sync` bắt duyệt lại work item, chấm lại 4 lượt, mở vòng rà mới. `main` đổi nhanh hơn một vòng rà thì có thể không bao giờ merge được.
2. Lệnh chấm hỏng một lần (mạng, hạn mức): đứng ở `session` mãi dù lệnh đã chạy lại được; chỉ người gõ `/aw tiếp` mới thoát.
3. File lạ trong worktree trước `implement`: `INV-017` báo `fix` mãi, bộ đếm lỗi đứng ở 1 vì artifact không đổi nên không thành `stuck`; guard cấm agent xoá file.
4. `state.json` hỏng: guard chặn agent, thông báo không chỉ lệnh cứu (`git checkout -- docs/aw/<việc>/state.json` chạy được).
5. Mất mạng khi máy chưa có engine trong đệm: hook chặn mọi tool, kể cả đọc file.
6. Engine có lỗi giữa việc: không vá tại chỗ được; phải phát hành, ghim, duyệt lời khai, `aw sync` (quay lại điểm 1; D-198 đã gặp ba lần).
7. Squash-merge khi đồng đội vừa sửa cùng file: engine không nhận ra đã merge, đòi `aw sync` rồi xung đột (chưa chạy tiếp tới `done`).

Đề xuất (a, b, c, d đã làm, d là SP17, D-241; e đã làm ở một repo thử, D-242): (a) lệnh chấm hỏng thì tự thử lại vài lần; (b) cùng một lỗi lặp mà không gì đổi thì thành `stuck`; (c) thông báo kèm lệnh cứu và một trang “khi engine hỏng”; (d) giảm giá của `sync`: giữ phán chấm khi nội dung không đổi, không rà lại khi commit mới không đụng file của việc (nới luật an toàn, cần `D-NNN`); (e) người gõ một việc thật ở repo không phải engine. Thứ tự đề xuất: a, b, c → e → d.

**SP11 — log chẩn đoán khi chạy ở repo đích: xong mã, phát hành cùng `dev13` (2026-12-29, D-226).** Mỗi lần chạy, engine ghi một dòng vào `.aw/log/<việc>.jsonl` ở checkout chính (git bỏ qua ở mọi repo; `AW_LOG=0` tắt): lệnh, bước, mã phát hiện, giờ, chỗ trong mã engine đã từ chối, lý do lệnh chấm hỏng, traceback. `aw log export` gom thành một file chỉ có mã và số đo (`--full` thêm lời engine đã nói). Ở repo này: `python tools/log_report.py <file>` chỉ ra bước tốn giờ, phát hiện lặp, chỗ dừng, guard chặn, lệnh chấm hỏng, engine lỗi. **File log không được lên GitHub của repo này** (người chốt): `.gitignore`, một test, và `log_report.py` từ chối file mà git không bỏ qua. Đã thử bằng `claude` thật ở repo tạm: giữ được lý do “hết hạn mức” của lệnh chấm, không có chữ người gõ. Hook chậm thêm 8–11 ms trên ~600 ms (giá biên dịch mã trong `.pyz`; gần hết 600 ms đó là nạp mã, chỗ đáng tối ưu nếu muốn hook nhanh). **Đã xong:** bản có log là `dev13`; log của buổi người gõ thật 2026-12-29 đã đọc (D-242).

**SP10a — xong (đóng 2026-12-29, D-242; plan duyệt 2026-12-24, D-215):** đưa người về vai quản lý qua lệnh trong phiên agent. Task 1–7 xong (D-216, D-217): `/aw`, `/aw <mã> …`, `/aw-approve`, `/aw-reject`, hook `UserPromptExpansion` và `Stop`, khoá khi ghi, e2e chỉ bằng hook. Lượt rà cả nhánh đã xong và đã sửa hết lỗi nặng (D-218; chỗ agent tự quyết ở D-219). Task 8 xong 2026-12-29: người tự gõ một việc tới `done` bằng `v2.0.0.dev13` (`docs/trial/demo/2026-12-29-SP10a-nguoi-go-that.md`); phần chưa chứng minh ở D-242. Script cũ `docs/trial/sp10a-task8-nguoi-go.sh` ghim bản dựng trước khi gộp, chỉ dùng lại sau khi đổi dòng ghim. Trước đó, buổi 2026-12-27 đã đưa việc thử `2026-12-27-ten-tinh-hien` tới `done` trên engine thật, nhưng mọi cổng người do agent gõ qua PTY theo lời “tự làm việc thay người”, nên **không** đóng SP10a. P1 đạt về hook; P2 đọc được hơn sau D-221; P4 hook chờ hết lượt; P3 chưa thử đúng câu spec. Hook `Stop` khi không chờ ai nay 0,94 giây (đích ≤ 1 giây, D-224).

**SP5b xong (2026-12-22, D-195):** `tools/agent/claude.py` là lệnh `Judge`, `Judge isolated`, `Review` cho Claude Code; `aw/repo.md` của repo này đã khai; FIND-21, FIND-22 đã sửa. **Đã xong (2026-12-23, D-198):** việc engine `bugfix` `2026-12-22-sua-can-bao-qua-cong-va-thong-diep-xac-nhan` (D-191 phát hiện 2 và 3) đi trọn vòng engine tới `done` và merge `aaeacce`; các cổng do agent gõ theo uỷ quyền D-196 (đã hết). Phép thử thật SP5b: lượt chấm qua lệnh dùng được (sau D-197); lượt rà qua lệnh đi trọn ở lượt 4 (sau D-199, D-200) nhưng cần 2–3 lần chạy mỗi lượt. **Còn của người:** `claude setup-token` (đăng nhập nhập tay có thể hết hạn); quyết khi nào gắn thẻ và ghim — `v2` đã có bốn thay đổi engine chưa phát hành (D-197, D-199, D-200, D-198). **Đã xong (2026-12-23, D-201):** lệnh `review` thiết kế lại — mô hình trả phần điền dạng cấu trúc, wrapper lắp vào khung; năm lần chạy thật, bốn lần nhận. **Việc INV-008 xong (2026-12-23, D-203, D-206):** `bugfix` `2026-12-23-inv-008-so-commit-diem-xuat-phat-tai-hien` merge `565985e`; hai bản sửa phụ D-204 (wrapper) và D-205 (engine) gộp sau đó. Uỷ quyền D-202 hết. Lần chạy thật đầu của lệnh rà mới trong vòng engine: báo cáo qua khuôn khung ngay, nhưng mỗi lượt cần nhiều lần chạy vì lỗi nhỏ ở dòng phán (D-204) và lỗi engine D-205. **Còn của người:** `claude setup-token`. **FIND-21 của D-206 xong (2026-12-23):** test `aw repro` thật ở điểm xuất phát mới, INV-008 đạt (`tests/engine/test_repro_base_commit.py`). **FIND-16 của D-206 xong (2026-12-23):** luật máy "mọi `D-NNN` được trích trong `src/`, `tests/`, `docs/specs/` phải có mục trong `docs/decisions.md`" là test `tests/engine/test_decision_refs.py`, chạy trong pytest của CI. **FIND-20 của D-206 xong (2026-12-23, D-207):** không sửa `review/2.md` đã duyệt (băm trong `state.json`); đính chính con trỏ đặt ở D-207. **Backlog D-206 (2) xong (2026-12-23, D-208):** CAP-require-06 bỏ qua nguồn đã bị thay (`Replaces`). **Backlog D-206 hết (2026-12-23, D-209):** từ chối nháp nguồn đã đóng gói sẵn; `aw next` chờ phiên đang mở, người thôi chờ bằng `aw continue`; gói cho người nói căn cứ của `met`; bỏ vòng import. **Phát hành `v2.0.0.dev11` (D-210):** `aw/repo.md` đã ghim; **người cần chạy `aw approve declaration` trên `v2` trước việc engine kế.** **Bước kế:** chọn một việc trong backlog của D-198 (giữ phán chấm khi digest artifact không đổi sau `sync`; `reproduction.json` nhiều test; `aw task done` kiểm độ phủ của `Proof`) (đề xuất: luật máy "mọi `D-NNN` được trích phải có mục" — nhỏ, bắt được lỗi vừa gặp; hoặc FIND-21); cổng người cần uỷ quyền mới.

**Ba việc theo uỷ quyền D-193 xong (2026-12-21, D-194):** nâng GitHub Action (`3e73818`); sửa lệnh `signals` (`a0498d2`: mốc theo giờ kết thúc của lần chạy phát hành, thấy cả lần CI tạo trước đó); trang `docs/guide/sau-khi-merge.md` kèm test trên `.pyz` (`6e35594`); FIND-19, FIND-20; checklist nhân bản bốn file ở spec SP4d4 §3; wrapper trên Release `v2.0.0.dev9` (D-192). **Trước khi `aw start` việc engine kế: người `aw approve declaration` trên `v2`** (lời khai đổi ở lần ghim `dev9`). **Còn lại, khi người muốn:** chạy lại ví dụ trọn luồng sau khi duyệt lời khai (cần người `approve declaration` trên một repo thử, D-192). Hiện không có việc engine nào đang mở.

**Việc `2026-12-19-ghi-ket-qua-merge-khi-cong-khai-dong`: xong (`done`), D-191.** Việc đã merge đi tới `done` qua cổng lời khai đóng vì đích bump engine, không cần `aw sync`; chạy thật với `v2.0.0.dev9` (merge ff `5484735`, bump + ghim `574eae1`, thẻ `v2.0.0.dev9`, `Window 1h`). Nhánh `aw/2026-12-19-ghi-ket-qua-merge-khi-cong-khai-dong` còn giữ (giữ nhánh như D-183); worktree đã gỡ 2026-12-21.

**SP9 đợt đầu đóng (2026-12-20, D-187–D-190)** — trang `docs/guide/cai-dat-va-loi.md`, bảng lỗi kiểm bằng wrapper thật (`tests/engine/test_guide.py`), ví dụ trọn luồng trong `claude-code.md`; merge PR #126, CI xanh. Chạy wrapper trên Release `v2.0.0.dev8` và `v2.0.0.dev9` thật: đạt (D-192). Chưa làm: ví dụ phần sau khi duyệt lời khai chưa chạy lại từ đầu đến cuối (cần người `approve declaration` trên một repo thử). **Lưu ý:** nhánh local `docs/sp9-dong-dot-dau` còn một commit chưa đẩy, chưa merge (`95ef06a`, 2026-12-20) ghi cùng kết quả dưới số D-191; khi tiếp tục nhánh đó: bỏ mục ấy (đã ghi thành D-192), rebase lên `v2`.

**SP5a đã đóng (2026-12-16, D-175)** — người quyết tiêu chí mới (cộng dồn bằng chứng 4 lần thử người-gõ), thay D-153 mục 5. Lần thử 4 (`2026-12-15-loc-marker-paste`, engine `v2.0.0.dev5`) tới done, merge ff lên `trial-target`: thay đổi `_typed` lọc marker bracketed-paste (D-172 phát hiện 5). Việc để sau của SP5: D-172 phát hiện 6–7 (backlog nhỏ gắn SP6/SP9).

**SP6a xong (2026-12-17, D-181)** — task 8 bước 4 ghi xong: việc `2026-12-17-goi-implement-task-tu` đi trọn 8 stage với `Release: yes`, máy lấy kết quả phát hành `success` (thẻ `v2.0.0.dev7`), sự cố thật `release.yml` failure thành OPS-1 và người quyết `new-work`. Chi tiết: mục "Kết quả thử repo thật" của `docs/plans/SP6a-release.md`.

**Bốn mục "việc kế" đã xong (2026-12-19, D-185):** (1) pin `Engine: 2.0.0.dev8` đã ghim (`febbb90`) và người đã `aw approve declaration` ở đích (`5ff81eb`), có trên `origin/v2`; (2) **OPS-1 đóng** — thẻ `v2.0.0.dev8`, run `50473270648` success với GitHub Release tạo tay trước bước publish (D-182 kiểm chứng trên thẻ thật); (3) **D-183 đã làm** — rule `CAP-plan-09` chỉ chấm bản chép hiện hành, lời nhắc `aw sync` nói đủ trình tự; việc cũ `2026-12-17-goi-implement-task-tu` lưu trữ (giữ nhánh, đã gỡ worktree); (4) **D-166 đã làm theo phương án A** (D-184) cùng D-151 #2, #3, #5, #7–9 — tất cả trong `v2.0.0.dev8`; `tools/signals/prometheus.py` đã chạy trên Prometheus thật (D-185).

**Việc `2026-12-18-sua-d166-d183-backlog`: xong (`done`).** Mã đã merge và phát hành `dev8` (chuỗi 1); chuỗi 2 sau `aw sync` chỉ còn hồ sơ, đóng bằng `Release: no`, merge ff `5ff81eb..c0ab4f6`, kết quả merge ở `aw-records` (`e0faf58`). Hiện không có việc engine nào đang mở. Nhánh `aw/2026-12-18-sua-d166-d183-backlog` và worktree `/home/dangminhphuc/github/agent-workflow.aw/2026-12-18-sua-d166-d183-backlog` còn giữ; gỡ worktree khi muốn (giữ nhánh như D-183). `aw status` hiện một dòng gạch ngang (`step: -`) cho việc đã lưu trữ — bình thường.

**SP6b xong (D-180):** chữ mới của `CAP-operate-01` (commit `feab17d`) đã ở `origin/v2`. Mục "còn mở" của D-166 (semantic đọc lời khai cho lượt tái hiện) đã đóng theo phương án A (D-184, phát hành `v2.0.0.dev8`; D-185). (Template riêng cho `Operate` đã làm: fixture test, D-180.)

Chi tiết các lần thử repo thật: `aw-trail2-logs/` (notes lần thử 3, 4 + hướng dẫn copy-paste cho người).

**Việc trong SP5a — xong hết:** lần thử người-gõ-thật (D-174, D-175); `/aw-approvals` in trình tự nhập thật (D-168); cache `aw guard` 13,3 s → 0,24 s (D-164); port D-151 #4 + đủ phần D-166 (D-167); nhóm sửa trải nghiệm người + release `v2.0.0.dev5` (D-173).

Test e2e `test_e2e_verify_5_scan_that_does_not_run` đã sửa theo đúng nghĩa D-154 (commit `dd4223c`); xung đột nghĩa còn lại (đường EXC cho `dast:not-run` không còn tới được sau D-154) là một phần phát hiện 3 của D-163.

Đã rà bằng reviewer mới (D-158): sửa C1, C2, I1, I3. Người đã quyết I2 và I4, sửa xong (D-159). Ba việc CI đã xử lý ngày 2026-12-14 (D-160, D-162); còn lại nếu người muốn: `Operate` chưa có template riêng.

Backlog nhỏ (thành việc riêng khi người muốn): `operate` không có lối ra tường minh khi hệ thống giám sát không báo tín hiệu nào trong khoảng (D-194); lát sau: `aw adapter claude` tự ghi ba dòng lệnh vào lời khai và chép `tools/agent/claude.py` (đổi `src/`, qua vòng engine; D-195);ba phát hiện nhỏ khi chạy thật (D-191: chữ "merge `<mã>`" của cảnh báo qua cổng, thông điệp commit của `aw confirm rollback`, ai ghi artifact `operate`); bốn phát hiện "chuỗi sync sau bump" với đề xuất (b)–(d) của D-185 (đề xuất (a) đã làm, D-191); năm điểm còn lại trong bảy điểm reviewer lượt rà 2 của D-191 thấy đáng ngờ nhưng chưa thành phát hiện (fetch mỗi lần cổng đóng, JSON `warnings` chưa lọc giống secret, `commit` lấy từ `evidence/review.json` không kiểm dạng, docstring `_merge_on_target`, `build` trả lời khai cho mọi lệnh của việc đã merge). Đã xong 2026-12-21 (D-194): FIND-19, FIND-20, điểm mù của `tools/release_signals.py`, D-172 #6–7, D-163 #4, hai câu spec cũ (SP4a §5.7, SP4d4 §5), nâng GitHub Action. Đã xong 2026-12-22 (D-195): FIND-21, FIND-22.

Lịch sử đã chuyển khỏi mục này (2026-12-14): chi tiết SP4 nằm ở `docs/decisions.md` (D-086…D-152) và mục “Kết quả thử repo thật” của từng plan SP4; chi tiết SP5 đến nay ở D-153…D-156 và `docs/specs/SP5a-poc.md`.

## Dự án con

| SP  | Tên                              | Trạng thái   | Spec | Plan |
|-----|----------------------------------|--------------|------|------|
| SP1 | Định nghĩa interface SDLC        | xong         | `docs/specs/SP1-interface.md` | `docs/plans/SP1-interface.md` |
| SP7 | Chọn lại tính năng của v1        | xong | `docs/specs/SP7-v1-features.md` | `docs/plans/SP7-v1-features.md` |
| SP2 | Trình biên dịch interface        | xong | `docs/specs/SP2-compiler.md` | `docs/plans/SP2-compiler.md` |
| SP3 | Mô hình làm việc của agent       | xong         | —    | —    |
| SP3a | ↳ Dữ liệu                       | xong         | `docs/specs/SP3a-data.md` | không cần (D-075) |
| SP3b | ↳ Vòng chạy                     | xong         | `docs/specs/SP3b-run.md` | không cần (D-082) |
| SP3c | ↳ Repo đích                     | xong         | `docs/specs/SP3c-repo.md` | không cần (D-085) |
| SP4 | Runtime engine                   | xong (2026-12-13, D-151: lần thử repo 1 `aw-trail` trọn vòng + 9 phát hiện ghi D-151; thẻ `v2.0.0.dev0` đã gắn; 4b1–4d4 có mục "Kết quả thử repo thật") | —    | —    |
| SP4a | ↳ Nền, `plan`, `require`        | xong         | `docs/specs/SP4a-core.md` | `docs/plans/SP4a-core.md` |
| SP4b1 | ↳ `design`, `breakdown`        | xong (D-151) | `docs/specs/SP4b1-design-breakdown.md` | `docs/plans/SP4b1-design-breakdown.md` |
| SP4b2 | ↳ `implement`                  | xong (D-151) | `docs/specs/SP4b2-implement.md` | `docs/plans/SP4b2-implement.md` |
| SP4c1 | ↳ `verify`, đo hiệu năng | xong (D-151) | `docs/specs/SP4c1-verify.md` | `docs/plans/SP4c1-verify.md` |
| SP4c2 | ↳ `deploy`, `sync`, `comment`, `import` | xong (D-151; bài tập `sync`/`comment`/`import` trên repo thật để lần sau, D-148; 2026-12-21, D-191: việc đã merge đi qua cổng lời khai đóng vì đích bump engine, chạy thật `v2.0.0.dev9`) | `docs/specs/SP4c2-deploy-sync-comment-import.md` | `docs/plans/SP4c2-deploy-sync-comment-import.md` |
| SP4d | ↳ Bảo mật, `operate`, phát hành (cắt 4d1 quét, 4d2 giữ dấu, 4d3 `operate`, 4d4 phát hành: D-116) | xong (D-151; 4d1–4d4, thẻ `v2.0.0.dev0`) | `docs/specs/SP4d1-scan.md` | `docs/plans/SP4d1-scan.md` |
| SP5 | Adapter                          | xong (2026-12-16, D-175: người đóng theo tiêu chí mới; 4 lần thử repo thật tới done; releases `dev1`…`dev5`; 2026-12-22, D-195: SP5b — `tools/agent/claude.py` là lệnh `Judge`/`Review` cho Claude Code, chờ người duyệt lời khai và phép thử trong vòng engine; 2026-12-28, D-225: mã chuyển vào engine, gọi bằng `aw agent claude …`) | `docs/specs/SP5a-adapter.md`, `docs/specs/SP5b-agent-commands.md` | `docs/plans/SP5a-adapter.md`, `docs/plans/SP5b-agent-commands.md` |
| SP6 | Điểm nối deploy/operate          | xong (2026-12-17, D-181: 6a thử thật `Release: yes` trọn vòng — thẻ `v2.0.0.dev7`; 6b mẫu lệnh `signals` + dọn `operate` xong, D-180; 2026-12-19, D-185: `prometheus.py` trên Prometheus thật, OPS-1 đóng ở thẻ `v2.0.0.dev8`; 2026-12-21, D-194: `release_signals.py` lấy mốc theo giờ kết thúc của lần chạy phát hành) | `docs/specs/SP6a-release.md` | `docs/plans/SP6a-release.md` |
| SP8 | Chuyển đổi từ v1                 | chưa cần     | —    | —    |
| SP9 | Tài liệu người dùng              | đóng đợt đầu (2026-12-20, D-187–D-190): cài đặt, bảng lỗi, ví dụ trọn luồng; chạy wrapper trên Release thật: xong (D-192); ví dụ sau khi duyệt lời khai còn mở; trang "sau khi merge" xong (D-194) | `docs/specs/SP9-tai-lieu.md` | `docs/plans/SP9-tai-lieu.md` |
| SP10 | Người quản lý: 4 lệnh, luật, gói một mã | đang làm (2026-12-24: spec duyệt D-213; plan SP10a duyệt D-215; 2026-12-27, D-222: việc thử đi `done` nhưng Task 8 người gõ chưa xong; 2026-12-28, D-225: gộp vào `v2`, thêm `/aw-setup`, `/aw-judge`, `## Worktree setup`, phát hành `v2.0.0.dev12`; 2026-12-29, D-242: đóng SP10a, còn SP10b, SP10c, SP10d; 2026-12-30, D-248: plan SP10c, SP10d, SP10b đã duyệt; D-251, D-252: SP10c xong mã, đã rà, ở nhánh làm việc; D-253: SP10d phần A xong mã, phần B: xong mã, đã rà (D-258), chờ người gõ một việc thật; D-254, D-255, D-256: SP10b xong mã, đã rà; cả ba chưa vào `v2`) | `docs/specs/SP10-nguoi-quan-ly.md` | `docs/plans/SP10a-kenh-goi.md`, `docs/plans/SP10b-chi-dao.md`, `docs/plans/SP10c-luat.md`, `docs/plans/SP10d-merge-va-mot-phien.md` |
| SP11 | Log chẩn đoán ở repo đích | xong mã (2026-12-29, D-226), phát hành cùng `dev13` | `docs/specs/SP11-log-chan-doan.md` | `docs/plans/SP11-log-chan-doan.md` |
| SP12 | Đo chi phí, `aw stats` | xong, đã merge (2026-12-29, D-227) | `docs/specs/SP12-chi-phi-va-stats.md` | không cần |
| SP13 | Gỡ ba chỗ kẹt | xong, đã merge (D-228) | `docs/specs/SP13-go-ket.md` | không cần |
| SP14 | Cổng PR, `aw gate` | xong mã, đã merge (D-229), chờ người bật | `docs/specs/SP14-cong-pr.md` | không cần |
| SP15 | Đo test bằng đột biến | xong mã, đã merge (D-230); câu luật `CAP-verify-13` chờ duyệt | `docs/specs/SP15-dot-bien.md` | không cần |
| SP16 | Đo agent chấm bằng bộ đề | xong mã, đã merge (D-231), chưa đo lần nào | `docs/specs/SP16-do-agent-cham.md` | không cần |
| SP17 | Giảm giá `aw sync` | nấc 1 và 2 xong, đã merge (D-241), phát hành cùng `dev14` | `docs/specs/SP17-giam-gia-sync.md` | `docs/plans/SP17-giam-gia-sync.md` |
| SP18 | Đường nhẹ cho việc nhỏ | **đóng (D-259)**: hai lần dừng nhờ luật, không cần mã | `docs/specs/SP18-duong-nhe.md` | `docs/plans/SP18-duong-nhe.md` |
| SP19 | Tìm yêu cầu mâu thuẫn, mơ hồ | xong mã, đã merge (D-233); câu luật `CAP-require-02` chờ đo rồi duyệt | `docs/specs/SP19-doi-chieu-yeu-cau.md` | không cần |
| SP20 | Đề xuất luật từ những lần người quyết, `aw lessons` | xong, đã merge (D-234) | `docs/specs/SP20-de-xuat-luat.md` | không cần |
| SP21 | Tính chất của yêu cầu, test sinh dữ liệu | xong, đã merge (D-235) | `docs/specs/SP21-tinh-chat.md` | không cần |
| SP22 | Task song song | đã đo, đề xuất chưa làm (D-236), chờ người quyết | `docs/specs/SP22-task-song-song.md` | — |
| SP23 | Hệ thống đang phải đúng điều gì, `aw spec` | bản thử xong, đã merge (D-237) | `docs/specs/SP23-spec-song.md` | không cần |
| SP24 | Báo ra ngoài, plugin, agent khác | xong mã, đã merge (D-238), plugin chưa phát hành | `docs/specs/SP24-bao-plugin-agent-khac.md` | không cần |
| SP25 | Duyệt gói `deploy` xong thì đẩy nhánh, mở PR | mã xong, đã rà và sửa (D-249, D-250), đã merge (PR #135), phát hành cùng `dev15` | `docs/specs/SP25-day-nhanh-mo-pr.md` | `docs/plans/SP25-day-nhanh-mo-pr.md` |
| SP26 | `aw sync` trước `implement` không làm kẹt việc | xong, đã merge (PR #137, D-265), phát hành cùng `dev16` | `docs/specs/SP26-sync-truoc-implement.md` | — |
| SP27 | Tự bump và phát hành sau khi merge vào `main` | mã xong (D-270), chờ `dev16` rồi mở PR | `docs/specs/SP27-auto-release-main.md` | `docs/plans/SP27-auto-release-main.md` |

Thứ tự: SP1 → SP7 → SP2 ∥ SP3 → SP4 → SP5 → SP6 (`docs/decisions.md` D-008); trong SP3: 3a → 3b → 3c (D-072). Trong SP4: 4a → 4b1 → 4b2 → 4c1 → 4c2 → 4d (D-086, D-097, D-107).

Trạng thái: `chưa bắt đầu` → `brainstorm` → `spec chờ duyệt` → `plan chờ duyệt` → `đang làm` → `xong`.

### Phạm vi từng dự án con

- **SP1 — Định nghĩa interface SDLC.** Danh sách stage; mỗi stage: định nghĩa, mục đích, input,
  output, ai cho kết thúc, capability, ví dụ vào/ra; invariant xuyên stage; job type; khuôn viết trang.
  Xong khi người duyệt từng trang. Chưa có code.
- **SP7 — Chọn lại tính năng của v1.** Mỗi tính năng v1 (ADR, luật nghiệp vụ `BR-`, `conventions.md`,
  bootstrap, trạng thái task, ship, cross-check stale…): đưa vào interface, bỏ (có lý do), hay để sau.
- **SP2 — Trình biên dịch interface.** File người → hợp đồng máy; báo lỗi theo dòng; kiểm bản đã commit
  khớp; kiểm tham chiếu. Unit test cho từng loại lỗi.
- **SP3 — Mô hình làm việc của agent.** Agent chạy một stage thế nào: đọc gì, ghi gì, dừng chờ người ở
  đâu, checker nào chạy; cấu trúc artifact ở repo đích; vào giữa chừng; mở lại quyết định. Hợp đồng
  agent-agnostic.
  - 3a — dữ liệu: artifact, định dạng, mã và con trỏ, dấu duyệt, chỗ nháp.
  - 3b — vòng chạy: đọc gì, dừng, chấm, làm lại, tiếp tục, vào giữa chừng, quyền, bằng chứng.
  - 3c — repo đích: lời khai, mặc định, cài lần đầu, tri thức bền vững.
- **SP4 — Runtime engine.** CLI `aw`, checker máy từng stage, đóng gói `.pyz`, wrapper tải theo phiên bản
  kiểm sha256, CI Linux/macOS/Windows.
- **SP5 — Adapter.** Sinh lệnh/skill/hook cho từng agent; Claude Code trước; tăng tốc không đổi kết quả.
- **SP6 — Điểm nối deploy/operate.** Hợp đồng input/output với CI/CD và observability; sự cố thành việc mới.
- **SP8 — Chuyển đổi từ v1.** Chưa cần.
- **SP9 — Tài liệu người dùng.** Cài đặt, ví dụ trọn luồng, xử lý lỗi; viết dần theo từng SP.
- **SP10 — Người quản lý.** Bốn lệnh trong phiên agent thay cho terminal; người đặt luật, agent trình ngoại lệ; gói một mã.
  Cắt lát 10a (kênh, gói) → 10b (chỉ đạo) → 10c (luật, sửa `interface/`) → 10d (merge, một phiên, tài liệu).
- **SP11 — Log chẩn đoán.** Engine để lại log ở máy chạy; người xuất một file; repo engine đọc để sửa và cải tiến. Không gửi đi đâu, không vào git.
- **SP12 tới SP18 — Cải tiến sau lần rà 2026-12-29.** Đo trước (SP12, SP16), gỡ chỗ kẹt (SP13), chặn ở PR (SP14), kiểm test (SP15), rồi mới giảm giá (SP17, SP18).
- **SP19 tới SP24 — Phần “hay, nhưng để sau” của cùng danh sách.** Yêu cầu chặt hơn trước khi viết mã (SP19, SP21), học từ hồ sơ cũ (SP20, SP23), đo task song song (SP22), và dễ dùng hơn (SP24).

## Cách dừng và tiếp tục

1. Chỉ dừng ở ranh giới: sau khi một quyết định đã ghi vào `docs/decisions.md`, hoặc sau khi một task đã
   commit. Không dừng giữa một thay đổi chưa ghi.
2. Trước khi dừng: sửa **Bước tiếp theo** — một câu đủ để người hay agent biết làm gì kế tiếp.
3. Commit sau mỗi quyết định hoặc mỗi lần duyệt, rồi push nhánh `main`.
4. Tiếp tục: phiên mới, "đọc `PROGRESS.md` và làm bước tiếp theo". Không cần nhớ gì từ phiên trước.

## Tài liệu

- `docs/decisions.md` — quyết định đã chốt và câu hỏi đang mở.
- `docs/specs/SPn-<tên>.md` — spec từng dự án con.
- `docs/plans/SPn-<tên>.md` — plan từng dự án con.
- `docs/specs/SP3-problems.md` — danh mục vấn đề của SP3, cái nào ưu tiên (tham chiếu).
- `docs/specs/SP3a-proposals.md` — phương án D1–D8 của 3a (đã chốt, D-073; giữ để tra).
- `interface/` — interface SDLC (SP1 xong, D-029).
- v1 (tham chiếu): nhánh `archived`, `/home/dangminhphuc/github/agent-workflow`.
