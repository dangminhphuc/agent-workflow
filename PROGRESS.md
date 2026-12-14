# Tiến độ engine v2

Điểm vào duy nhất khi tiếp tục. Mở phiên mới (người hay agent bất kỳ): đọc file này, làm **Bước tiếp theo**.

## Bước tiếp theo

**SP4 XONG (2026-12-13, D-151).** Lần thử repo thật repo 1 (`aw-trail`) chạy trọn vòng việc `2026-12-13-hien-stderr-khi-test-hong` bằng bản Release `v2.0.0.dev0` (duyệt do agent gõ theo D-149/D-150): done, merge `81b496a..20773a3` lên `origin/trial-target`, `aw-records` trên origin, log ở `aw-trail-logs/`. 9 phát hiện ghi ở D-151 (chưa sửa, lý do kèm mỗi mục).

**Làm ngay (D-153, 2026-12-14):** SP5 mở lại, giữ D-122…D-127. Thứ tự: (1) ~~sửa phát hiện 1 của D-151 trong engine~~ **xong 2026-12-14 (D-154)**: thông báo kèm mã thoát và dòng cuối output khi không có báo cáo, nêu tên chương trình và `PATH` khi không tìm thấy; lượt máy chạy của `verify` không cho kết quả thì không lưu, `aw next` trả `human` rồi lần sau chạy lại (full unit 2637 đạt `-n auto`, mypy sạch); (2) bốn POC **xong 2026-12-14** (`docs/specs/SP5a-poc.md`): `!` không là terminal (giữ D-124 A); hook sửa lệnh bằng `updatedInput` và chặn kèm lời chỉ dẫn được (D-122 C làm được); subagent `tools: ""` không có tool nào (D-126 mục 3 làm được); sandbox tắt im lặng khi thiếu `bwrap`/`socat` (không dựa vào sandbox); (3) spec SP5a **đã duyệt (D-155)**: `docs/specs/SP5a-adapter.md`. Plan `docs/plans/SP5a-adapter.md` **đã duyệt (D-156)**, chưa bắt đầu. **Tiếp theo:** người chọn cách làm (subagent-driven hay native; đề xuất native), rồi Task 1 của plan (thử tay: hook không khởi động được thì tool có chạy không; người mở phiên Claude Code ở `/home/dangminhphuc/github/aw-poc-sp5a`); (thêm: `/aw-approvals` in trình tự nhập; tiêu chí xong = lần thử repo 2 có người gõ duyệt, agent chỉ dùng `/aw-next`). Các phát hiện 2–9 của D-151 vẫn là backlog nhỏ.

**Đã xong 2026-12-13 (D-152):** sửa stderr đã port về engine (`src/aw/declaration.py` + `tests/engine/test_declaration_stderr.py`; full unit 2626 đạt `-n auto`, mypy sạch).

**Đã xong 2026-12-13 (điều kiện 3 của D-147):** gắn thẻ `v2.0.0.dev0` trên `9b91f2e`; run `release` `49067534851` xanh (ci trên thẻ xanh, 3.x). Release có `aw.pyz` và `aw.pyz.sha256`; sha256 tải về khớp file `.sha256` (`8c4505d5…3854b`), `python3 -I -S aw.pyz --version` in `2.0.0.dev0`. Ở repo thử rỗng (không có mã engine): `aw init` bằng bản Release tạo `aw/aw.py` và `aw/repo.md` (nhánh `aw/setup`, `Engine: 2.0.0.dev0 sha256:8c4505d5…3854b`); `python3 aw/aw.py --version` in `2.0.0.dev0`, exit 0. Chưa kiểm wrapper lấy `.pyz` từ mạng hay cache.

**Đã làm 2026-12-13 (CI):** CI thử trên `release-dry-run` ở commit `6709875` (sửa e2e: ghim `Engine` bằng sha256 của `.pyz` đang test). Job `ubuntu 3.9` đã huỷ, không có kết quả (run `49057255921`). Quyết định D-146: bỏ `3.9` khỏi `ci.yml`, chỉ giữ `3.x` (lý do và rủi ro trong D-146). Run `ci` trên `v2` (`49064780854`, commit `219bea7`, chỉ 3.x) **xanh** sau 29 phút. Đã xoá nhánh `release-dry-run` trên origin và bỏ trigger của nó khỏi `release.yml` (commit `dc32e36`). Thẻ `v2.0.0.dev0` đã gắn (mục đầu). Plan SP4b1, 4b2, 4c1, 4c2, 4d1 đã sửa theo CI hiện tại (Ubuntu, 3.x; commit `4015af9`).

Nguyên nhân chậm của `3.9` chưa xác định (phiên bản Python hay máy runner); mọi test đều chậm khoảng 3 lần, không có test riêng nào gây chậm. Nếu sau này cần `3.9` trở lại, xem `nproc` và phiên bản Python trong log.

**Đã làm 2026-12-12:** rà nhánh SP4d4 và sửa hai lỗi quan trọng (`D-143`): thẻ `v*` chạy `ci` (gọi lại `ci.yml`) trước khi tạo Release; `aw init` commit `aw/aw.py` lên nhánh `aw/setup`. Kiểm: test liên quan 349 đạt, mypy sạch; chưa chạy lại toàn bộ suite và e2e sau sửa.

**Lần thử repo thật (chưa rõ 2026-12-12):** ghi nhận cũ 2026-12-10 dưới đây vẫn là trạng thái cuối cùng biết; clone `aw-trial` không thấy ở `/home/dangminhphuc/github/`.

Trạng thái 2026-12-10: mọi lát SP4b1→SP4d3 đã code xong; lần thử repo thật đã chạy tới `implement` của việc `2026-12-10-m5-aw-records` (ghi chép giữa chừng ở mục "Kết quả thử repo thật" của `docs/plans/SP4b1-design-breakdown.md`; chưa lát nào đóng được). SP4d3 (`operate`, D-135…D-138) code xong 7 task, một reviewer độc lập đã rà và đã sửa bốn lỗi quan trọng; suite đơn vị 2549 đạt trước đợt sửa, các file liên quan đạt sau; **bộ e2e đầy đủ đã đạt trên CI Ubuntu/macOS** (run `48513306171`, bước cuối gồm đủ 62 e2e); Windows bỏ qua theo D-139/D-140 (đã bỏ `windows-latest` khỏi matrix CI). Còn: **người** thử repo thật (một việc `Release: no` phải `aw next` ra `done`; nhánh có tín hiệu chỉ kiểm được bằng dữ liệu dựng sẵn tới SP6; xoá một tệp dấu, `aw next` phải chặn). SP4d4 (wrapper `aw/aw.py` + `release.yml`, D-141, D-142) **code xong 6 task**, chờ rà cả nhánh và người thử thật: gắn thẻ `v2.0.0.dev0`, xem Release có `aw.pyz` và `aw.pyz.sha256`, chạy `python3 aw/aw.py --version` ở repo đích không có mã nguồn engine. Checklist gộp để người thử: `docs/trial/CHECKLIST-repo-that.md` (chạy theo phần 0→5, ghi kết quả vào plan của từng lát, rồi phần 6).

**Lần thử repo thật đang làm (từ 2026-12-09)**, theo `docs/trial/CHECKLIST-repo-that.md` trong clone `/home/dangminhphuc/github/aw-trial`. **Phần 0 xong (2026-12-10):** lời khai (5 dòng `implement`/`test`, 5 dòng `verify`/`e2e`, chia bằng file và `-k`) đã duyệt (commit `38d1040` ở clone) và đã merge vào `v2` (`49d86d5`, đã push). `declaration check --run` đạt cả 10 lệnh: 2434 test unit và 62 test e2e, 0 hỏng; mỗi lệnh dưới 600 giây (`declaration.TIMEOUT`), sát nhất là `test_loop_deploy` 571 giây (đề xuất tách thành `-k merge` / `-k "not merge"` khi nó vượt, chưa làm). **Tiếp theo (phần 1):** người `aw start <YYYY-MM-DD>-<tên> --target v2` trong clone, mở agent trong worktree `../aw-trial.aw/<tên>` chạy `aw next` theo gói, người gõ các lệnh chỉ người; ghi kết quả từng lát vào mục "Kết quả thử repo thật" của plan. Phát hiện cần ghi vào kết quả thử: suite unit 2144 giây vượt cả `runner.RUN_TIMEOUT = 1800` (một lệnh test không đủ ở `implement`, phải tách); checklist thiếu `pip install -e .` (đã sửa); duyệt cần `git config user.name`/`user.email` trong clone, nếu không thì dừng.

**D-128 (2026-12-10):** `aw save` của kết quả chấm viết tay nay kiểm con trỏ ngay (`judge.save_result`; suite 2441 đạt); chưa build lại `aw.pyz` của lần thử. Đã sửa (D-129): `aw save` một work item sửa tay chỉ commit `state.json`, bỏ sót chính file. Gặp thêm: chạy `aw` mà `PATH` không có venv của repo thì lệnh `python3 -m pytest` của lời khai chạy bằng Python hệ thống, lượt test ở điểm xuất phát hỏng (`No module named pytest`) và dừng chờ người; chạy lại với venv trong `PATH` thì đạt. Việc thử `2026-12-10-m5-aw-records` đã qua `plan`→`breakdown`, đang ở `implement` (lượt chạy test ở điểm xuất phát chạy lại sau khi `PATH` thiếu venv làm nó hỏng).

SP5 đã brainstorm xong (D-122…D-127, chưa code, chưa spec): cắt SP5a (`aw guard`, hook, `/aw-start`, `/aw-next`, `/aw-approvals`) và SP5b (subagent cho bước `session`); kéo góp ý PR và ticket sang SP6. Theo D-008, spec SP5a (kèm bốn POC ở D-127) viết sau khi xong SP4, trừ khi lần thử repo thật cho thấy agent hay lách quy trình.

SP4d đã cắt bốn lát (D-116); spec 4d1 (`docs/specs/SP4d1-scan.md`, D-117) đã duyệt (D-118); plan `docs/plans/SP4d1-scan.md` (D-119) đã duyệt (D-120); code xong 6 task, đã rà cả nhánh và sửa một lượt (D-121; suite 2502 đạt). Còn: **người** thử repo thật với công cụ thật (mục cuối plan). Xong thì SP4d2 (brainstorm). SP4c2 vẫn còn lần thử repo thật của người (Task 1, CI Windows, tạm hoãn).

SP4c2: code xong Task 2–11 (D-115: đã rà cả nhánh bằng reviewer mới, sửa một lượt). Còn: **người** thử repo thật có `origin` (`sync`, `comment`, một lần merge thật; ghi vào mục cuối `docs/plans/SP4c2-deploy-sync-comment-import.md`). Task 1 (CI Windows xanh) **bỏ qua theo D-139** (2026-12-10; trước đó tạm hoãn 2026-12-08: không chạy CI Windows lúc này; Ubuntu/macOS xanh ở run `48513306171`). Chỉ còn M5 là lỗi nhỏ chưa sửa (D-115). Xong thì SP4d (`operate`).

SP4c1: code xong 11 task, đã rà cả nhánh bằng reviewer mới và sửa một lượt (D-111; suite 2202 đạt, 2 bỏ qua). Còn: **người** thử repo thật (mục cuối `docs/plans/SP4c1-verify.md`, sau lần thử SP4b1, SP4b2). CI Windows đỏ từ SP4b2 (test khai lệnh với đường dẫn Windows không đặt trong nháy), chưa sửa; Windows skip theo D-139 nên không chặn. Tiếp theo: SP4c2 (brainstorm).

SP4b2: code xong 11 task (Task 11 chạy kịch bản đầu cuối trên `.pyz`; build hai lần cho cùng sha256). Đã rà cả nhánh bằng reviewer mới và sửa một lượt (D-106; suite 1978 đạt, e2e 33 đạt). Còn: **người** thử repo thật theo mục "Kết quả thử repo thật" cuối `docs/plans/SP4b2-implement.md` (Step 6, cùng lần thử SP4b1: D-103.1). Xong thì SP4c1.

SP4b1: code xong, đã rà cả nhánh và sửa cả lỗi nhỏ. Còn: **người** thử repo thật (gộp với lần thử SP4b2).

SP4a: xong (Task 1–11; commit Task 11 `ea003e0`). Thử tay trên Windows bị bỏ qua theo quyết định của người; CI Windows không chờ để đóng lát, nên chưa xác minh xanh trên Windows (run `46489723713`).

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
| SP4b1 | ↳ `design`, `breakdown`        | code xong, đã rà, chờ thử repo thật (gộp với SP4b2) | `docs/specs/SP4b1-design-breakdown.md` | `docs/plans/SP4b1-design-breakdown.md` |
| SP4b2 | ↳ `implement`                  | code xong, đã rà, chờ thử repo thật | `docs/specs/SP4b2-implement.md` | `docs/plans/SP4b2-implement.md` |
| SP4c1 | ↳ `verify`, đo hiệu năng | code xong, đã rà, chờ thử repo thật | `docs/specs/SP4c1-verify.md` | `docs/plans/SP4c1-verify.md` |
| SP4c2 | ↳ `deploy`, `sync`, `comment`, `import` | code xong, đã rà; chờ người thử repo thật (CI Windows bỏ qua: D-139) | `docs/specs/SP4c2-deploy-sync-comment-import.md` | `docs/plans/SP4c2-deploy-sync-comment-import.md` |
| SP4d | ↳ Bảo mật, `operate`, phát hành (cắt 4d1 quét, 4d2 giữ dấu, 4d3 `operate`, 4d4 phát hành: D-116) | 4d1, 4d2, 4d3 code xong, chờ người thử repo thật (D-121, D-134, D-138); 4d4 code xong (spec D-141, duyệt D-142; rà và sửa D-143: thẻ chờ CI, `aw init` commit `aw/aw.py`), CI trên `v2` xanh với 3.x (run `49064780854`); nhánh `release-dry-run` đã xoá (`dc32e36`); thẻ `v2.0.0.dev0` đã gắn 2026-12-13 (Release `49067534851`); còn người thử repo thật | `docs/specs/SP4d1-scan.md` | `docs/plans/SP4d1-scan.md` |
| SP5 | Adapter                          | brainstorm xong (D-122…D-127, D-153); venv/`PATH` đã sửa (D-154); 4 POC xong; spec SP5a đã duyệt (D-155); plan đã duyệt (D-156), chưa làm | `docs/specs/SP5a-adapter.md` | `docs/plans/SP5a-adapter.md` |
| SP6 | Điểm nối deploy/operate          | chưa bắt đầu | —    | —    |
| SP8 | Chuyển đổi từ v1                 | chưa cần     | —    | —    |
| SP9 | Tài liệu người dùng              | rải theo SP  | —    | —    |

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

## Cách dừng và tiếp tục

1. Chỉ dừng ở ranh giới: sau khi một quyết định đã ghi vào `docs/decisions.md`, hoặc sau khi một task đã
   commit. Không dừng giữa một thay đổi chưa ghi.
2. Trước khi dừng: sửa **Bước tiếp theo** — một câu đủ để người hay agent biết làm gì kế tiếp.
3. Commit sau mỗi quyết định hoặc mỗi lần duyệt, rồi push nhánh `v2`.
4. Tiếp tục: phiên mới, "đọc `PROGRESS.md` và làm bước tiếp theo". Không cần nhớ gì từ phiên trước.

## Tài liệu

- `docs/decisions.md` — quyết định đã chốt và câu hỏi đang mở.
- `docs/specs/SPn-<tên>.md` — spec từng dự án con.
- `docs/plans/SPn-<tên>.md` — plan từng dự án con.
- `docs/specs/SP3-problems.md` — danh mục vấn đề của SP3, cái nào ưu tiên (tham chiếu).
- `docs/specs/SP3a-proposals.md` — phương án D1–D8 của 3a (đã chốt, D-073; giữ để tra).
- `interface/` — interface SDLC (SP1 xong, D-029).
- v1 (tham chiếu): nhánh `main`, `/home/dangminhphuc/github/agent-workflow`.
