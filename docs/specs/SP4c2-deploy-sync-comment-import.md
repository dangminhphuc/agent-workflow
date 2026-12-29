# SP4c2 — Engine: `deploy`, `sync`, `comment`, `import`

Trạng thái: **đã duyệt** (D-113). Quyết định nền: D-107 (mục 1, 2, 8–12), D-110, D-112. Luật: `interface/stages/06-deploy.md`, `interface/invariants.md`. Dữ liệu: `docs/specs/SP3a-data.md` (`delivery.md`, `delivery-result.md`, `aw-records`, `## Outside plan`, `CMT-n`, `comments.md`, §5.7 dấu). Vòng chạy: `docs/specs/SP3b-run.md` §5.12–5.14. Khung đã có: SP4a, SP4b1, SP4b2, SP4c1. Lần này chỉ dùng `git`, không có `gh` (người chọn).

## 1. Mục tiêu và vì sao

Sau `verify`, một báo cáo ghi `merge` đã được người xác nhận. Thiếu lát này thì không có đường nào đưa thay đổi đã rà vào nhánh đích, không kéo được nhánh đích mới về giữa chừng, và góp ý PR không vào được máy.

**Xong lát này:** trên repo mẫu có remote `origin`, bản `.pyz` ở Linux, macOS, Windows chạy được bốn đường:
- báo cáo `merge` đã duyệt → người đặt `Release` “không” và xác nhận → người merge bằng git (fast-forward, merge commit hay squash) → lần `next` sau máy ghi `delivery-result.md` lên `aw-records`, việc xong;
- nhánh việc lạc sau nhánh đích → `aw sync` → xung đột được giải và khai → `plan` mở lại với điểm xuất phát mới → rà phần đổi;
- người dán góp ý PR bằng `aw comment` → agent điền và phân loại → người quyết từng mục → `verify` hoặc `plan` mở lại, hay agent soạn câu trả lời;
- `aw import` một artifact có sẵn → agent chuyển vào khuôn → đi đủ kiểm, chấm, duyệt như luồng thường.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- `CAP-deploy-01`, `03` và phần “không phát hành” của `CAP-deploy-04` có nơi giữ bằng máy; `CAP-deploy-02` có nơi giữ bằng người (§5.9).
- Máy không merge; người merge bằng cách của họ, máy chỉ nhận ra kết quả.
- Nhánh ghi chép `aw-records` (SP3a §5.1) có thật: máy tạo, ghi, đẩy.
- Mọi thao tác git đi qua `git` với danh sách tham số, không qua shell.
- CI Windows xanh lại (việc đầu tiên của lát).

Không mục tiêu:
- Phát hành (`Release: yes`), kết quả từ hệ thống triển khai, đường lui chạy thật: SP6. `Release: yes` thì `next` dừng trước merge, nói “chưa làm, thuộc SP6”.
- `operate`, `OPS-n`, `operational-feedback.md`: SP4d.
- Dùng `gh` hay API của GitHub: người chọn chỉ `git`.
- Tự kéo góp ý từ PR: SP5 (D-067).
- Hook chặn lệnh của agent (kể cả `git merge`, `git push` vào nhánh đích): SP5.

Phản mục tiêu:
- Máy merge, hoặc agent merge.
- Thay đổi đã rà đổi mà không qua `verify` lại.
- Góp ý hay file nhập có secret được ghi vào việc, hoặc in lại ra terminal.
- Agent sửa file đến từ nhánh đích mà không được khai.
- Nhập một kết luận mà quy trình đòi agent rà độc lập hay máy làm ra (`review-report`, bằng chứng, dấu).

## 3. Ràng buộc
- Như SP4a §3: Python ≥ 3.9, chỉ thư viện chuẩn, `mypy --strict`, unit test từng thành phần. Cần `git`.
- Chạy trên Linux, macOS, Windows. Lát này không thêm chỗ nào tạo lệnh bằng chuỗi nối; mọi lệnh git truyền danh sách tham số.
- Remote duy nhất là `origin` (như `work.target_refs` hiện có). Không có `origin`: `sync`, cổng `deploy` và ghi `aw-records` báo lỗi rõ. Không tự đặt remote.
- Lệnh git chạy không hỏi (`GIT_TERMINAL_PROMPT=0`); `fetch`, `push` hỏng thì báo nguyên nhân git trả, không treo.
- Nhánh đích lấy từ `Target` ở đầu `work-item.md` (SP3a §5.4), chốt ở `plan`. Không đoán từ `origin/HEAD`.
- Lệnh của người đòi terminal thật (SP3a §5.7), như các stage trước.

## 4. Phương án

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| Nhận ra merge | ba đường theo thứ tự: fast-forward, commit merge, so nội dung trong lịch sử nhánh đích (§5.2.2); so theo **phiên bản thay đổi**, không theo mã commit | chỉ commit merge: `git merge` sau `sync` là fast-forward, squash và rebase cũng không có commit merge; so mã commit: sau khi rà còn commit `docs/aw/` nên đầu nhánh việc ≠ commit đã rà; chỉ nhìn đầu nhánh đích: có người sửa tiếp sau squash thì kẹt mãi |
| Người merge | `Merged by` = người đã `confirm rollback`; tác giả commit ghi kèm để tham khảo | tác giả commit: squash trên GitHub mang tên tác giả PR, fast-forward mang tên người viết commit cuối |
| Kéo nhánh đích về | `git fetch origin <Target>`, rồi `git merge --no-ff` vào nhánh việc | rebase: viết lại commit đã rà, mất con trỏ trong báo cáo (SP3b §5.12) |
| Góp ý | mỗi `aw comment` một `CMT-n`; máy ghi nguyên văn, agent điền phần còn lại | máy tự đọc `Author`, `Link`: chữ dán vào không có khuôn; API PR: trái người chọn chỉ dùng git |
| Nhập | máy giữ file gốc ở `imports/`; agent chuyển sang khuôn và `aw save` | máy tự chuyển: tài liệu ngoài không theo khuôn Markdown của aw |
| `Release: yes` | dừng trước merge tới SP6 | làm một phần: nửa đường lui không kiểm được |

## 5. Thiết kế

### 5.1 Lệnh

| Ai | Lệnh | Làm gì |
|---|---|---|
| máy | (trong `next`) | kiểm nhánh việc chứa đầu nhánh đích (§5.3); ghi khung `delivery.md`; cổng `CAP-deploy-01`; nhận ra merge; ghi `aw-records` |
| agent | `aw save delivery.md` | phần agent của `delivery.md` (`Environment`, `## Rollback`), không phải `Release` |
| người | `aw set head Release "no: <lý do>"` | đặt `Release`†; `no` thiếu lý do bị từ chối; `yes` được ghi nhưng `next` dừng (SP6) |
| người | `aw confirm rollback` | xác nhận phần “không phát hành”: phủ `Release` và `## Rollback` (SP3a §5.7, kiểu `confirm`) |
| agent | `aw sync`, `aw sync --continue`, `aw sync --abort` | kéo nhánh đích vào nhánh việc (§5.4), khi `next` yêu cầu |
| người | `aw comment [<file>]` | đưa một góp ý PR vào `comments.md` thành một `CMT-n` (§5.5) |
| agent | `aw save comments.md` | điền `Author`, `Link`, `Location`, `Proposed`, `Reply` |
| người | `aw set CMT-n Decision fix\|reply\|"skip: <lý do>"` | quyết từng góp ý; như `set FIND-n` |
| người | `aw import <artifact> <file>` | nhập tài liệu có sẵn cho một artifact (§5.6) |
| người | `aw start <tên> --target <nhánh> --from <nhánh>` | nhận mã đã viết trên một nhánh có sẵn (§5.6) |

Không có `aw approve delivery`: `delivery` có Approval `no` (`06-deploy.md`, Rationale); người xác nhận từng phần.

### 5.2 `deploy`

**5.2.1 Đường đi.**
1. Vào khi: báo cáo `verify` hiện hành đã duyệt, phán quyết `merge`.
2. Máy ghi khung `delivery.md` (SP3a §5.4: `Release`†, `Environment`, `## Rollback`). Agent điền `## Rollback`: với việc không phát hành, chỉ ghi “không phát hành” và lý do đề xuất để người đọc; agent không ghi `Release`.
3. Người `aw set head Release "no: <lý do>"`, rồi `aw confirm rollback`. Sửa `Release` hay `## Rollback` sau khi xác nhận thì dấu hết hiệu lực, phải xác nhận lại (`CAP-deploy-03`).
4. **Cổng `CAP-deploy-01`**, máy chạy mỗi lần `next` cho tới khi nhận ra merge; không đạt thì `next` không bảo người merge và nói bước kế:
   - phiên bản thay đổi ở đầu nhánh việc (`git.change_version`, đã bỏ `docs/aw/`) trùng `Change version` của báo cáo đã duyệt; lệch → mở lại `verify` (hay `implement` nếu checker của nó hỏng);
   - phán quyết là `merge`, dấu duyệt báo cáo còn hiệu lực; checker của `verify` chạy lại đạt (giữ INV-002, INV-007, INV-018 tới lúc merge);
   - nhánh việc chứa đầu `origin/<Target>` (§5.3); thiếu → `aw sync`;
   - không còn `CMT-n` chưa quyết, và mọi `CMT-n` quyết `fix` đã đi xong đường của nó (§5.5);
   - `Release` là `no` có lý do và dấu `confirm rollback` khớp; `yes` → dừng, “chưa làm, thuộc SP6”.
5. Cổng đạt: `next` bảo người merge bằng cách của họ (git hay GitHub), rồi gọi `next`. Agent không merge (`CAP-deploy-02`, §5.9).
6. `next` sau đó: máy nhận ra merge (§5.2.2). Chưa thấy → nói “chưa thấy merge”, kèm thời điểm fetch cuối. Thấy → ghi `delivery-result.md` lên `aw-records` (§5.7); việc không phát hành xong (`CAP-deploy-04`).
7. **Merge lệch phiên bản**: thấy merge nhưng phiên bản đã merge không trùng phiên bản đã rà (ví dụ agent commit sau khi rà và người vẫn merge). Máy vẫn ghi `delivery-result.md` với dòng `Mismatch`; stage **không** xong. Không quay lại `implement` được vì thay đổi đã merge (`06-deploy.md`); `next` gợi ý mở việc mới bằng `aw start` với nguồn trỏ về việc này.

**5.2.2 Nhận ra merge.** Gọi `R` là phiên bản đã rà, `C` là commit được rà (`Change version` của báo cáo, commit ghi ở `evidence/review.json`), `T` là `origin/<Target>` sau `git fetch origin <Target>` (fetch hỏng → dùng ref đã có, báo thời điểm fetch cuối). Thử theo thứ tự, dừng ở đường đầu tiên khớp:
- **(0) Fast-forward hay merge thường:** có commit trên `T` mà `change_version` = `R` và là con cháu của `C`, hoặc chính `C` nằm trong lịch sử `T` mà commit con trên `T` không đổi file nào ngoài `docs/aw/` → ghi commit đầu tiên như vậy. Khi nhánh việc còn tồn tại, commit ghi là commit mới nhất trên đường first-parent của `T` mà nhánh việc còn giữ trên đường first-parent của chính nó: nhánh việc đi tiếp sau merge bằng các commit `docs/aw/` của máy thì commit đó không đổi, nên trùng `Merge commit` của `delivery-result.md` đã ghi (D-191, phát hiện 2); không giữ commit nào thì ghi `C`.
- **(a) Commit merge:** có commit merge trên `T` mà một cha mang phiên bản `R` (cha là `C` hay commit sau `C` chỉ đổi `docs/aw/`) → ghi commit merge đó.
- **(b) So nội dung (squash, rebase, cherry-pick):** duyệt các commit trên `T` từ `Base` trở đi, cũ tới mới (để ghi chính commit squash, không phải commit sửa tiếp sau nó); commit đầu tiên mà mọi file của thay đổi (`git.changed(Base, C)`, bỏ `docs/aw/`) có cùng mode và blob như ở `C`, và mọi file thay đổi xoá đều vắng → ghi commit đó. Thay đổi về sau trên `T` ở file khác hay ở cùng file không làm (b) hỏng, vì (b) xét lịch sử chứ không chỉ đầu `T`.
- Không đường nào khớp → chưa merge; nếu đầu `T` có một phần file khớp thì báo file lệch.

Chỉ (0) và (a) cho biết chắc phiên bản đã merge bằng `R`; (b) ghi `Merged version` là `R` kèm `Detected: content` để người đọc biết đây là so nội dung.

### 5.3 Nhánh việc chứa đầu nhánh đích (D-080)
Máy kiểm `git merge-base --is-ancestor <đầu T> HEAD` ở hai chỗ, sau `git fetch origin <Target>`:
- trước khi mở một lượt rà mới ở `verify` (để khỏi rà hai lần) — cổng mới thêm vào vòng `verify` của SP4c1;
- ở cổng `CAP-deploy-01` (§5.2.1 bước 4).

Không đạt → bước kế là `aw sync`. Fetch hỏng (mất mạng) → dùng ref đã có, kèm lời báo thời điểm fetch cuối; không chặn vì mạng.
- Việc `bugfix` sau `sync`: điểm xuất phát mới đòi chạy lại `aw repro` ở điểm xuất phát hiện thời (INV-008, D-203).

### 5.4 `sync` (SP3b §5.12)
1. `aw sync`: cây làm việc phải sạch; `git fetch origin <Target>`, rồi `git merge --no-ff --no-edit origin/<Target>` vào nhánh việc.
2. Không xung đột: máy ghi commit merge. File đến từ nhánh đích không tính là agent sửa (D-107.10), không cần khai.
3. Xung đột: git dừng giữa merge; máy in danh sách file xung đột và dừng. Agent sửa file, khai mỗi file đã giải ở `## Outside plan` của `change.md` với task cuối, `aw save change.md`, rồi `aw sync --continue`. Máy chỉ hoàn tất (`git commit` của merge đang dở) khi: `git ls-files -u` rỗng; không file nào trong danh sách còn dòng dấu xung đột (`<<<<<<<`, `=======`, `>>>>>>>` ở đầu dòng); mọi file trong danh sách có dòng ở `## Outside plan`. Thiếu → từ chối, nêu file. `aw sync --abort` chạy `git merge --abort`.
4. (Từ D-241: merge sạch và nhánh đích không đụng gì mà việc dựa vào thì máy tự dời điểm xuất phát, bỏ qua bước 4 và 5; điều kiện ở SP17 §8.) Merge xong, cùng commit đó: máy đặt `proposed_base` = đầu `T` trong `state.json` và mở lại `plan` (`reopen` ghi lý do `sync`). Tới khi `plan` được duyệt lại, `next` chỉ đưa `plan`; không checker nào sau `plan` chạy với `Base` cũ, nên file từ nhánh đích không bị coi là agent sửa.
5. Người xác nhận `Base` mới, chỉ thấy phần đổi (D-069). Máy chạy lại test và quét trên điểm xuất phát mới và trên thay đổi; agent xét điểm xuất phát mới với thiết kế và kế hoạch, thêm vào danh sách làm lại nếu cần; `verify` rà phần đổi (D-076).
6. Lời chấp nhận cũ: đã có từ SP4c1 (`CAP-verify-19`, agent rà phán, `keep.drop_acceptance`). `sync` chỉ cần làm phiên bản đổi để `verify` mở lượt mới; không thêm cơ chế.

### 5.5 `comment` (D-067, SP3b §5.13)
1. `aw comment` đọc một góp ý: từ `<file>` nếu có, không thì từ terminal tới hết (Ctrl-D, Ctrl-Z trên Windows). Mỗi lần là đúng một góp ý; nhiều góp ý thì chạy nhiều lần.
2. Quét secret (SP4a §5.4) trước khi ghi; có secret → từ chối, không ghi gì, không in lại đoạn có secret, chỉ nêu loại và số dòng.
3. Máy cấp `CMT-n` (bộ đếm `state.json`), ghi `## CMT-n` với nguyên văn trong khối trích `>`, `Author`, `Link`, `Location`, `Proposed` để `unknown`, commit. Máy giữ dấu vân tay nguyên văn; `aw save comments.md` sửa nguyên văn thì bị từ chối.
4. Agent điền `Author`, `Link`, `Location` từ chữ đã dán (không thấy thì để `unknown`), và `Proposed` (`question`, `code`, `requirement`; SP3a).
5. Người `aw set CMT-n Decision …`: `fix` (chỉ cho `code`, `requirement`), `reply`, hay `skip: <lý do>`. Dấu phủ mục đó (SP3a §5.7).
6. Sau khi quyết:
   - `code` + `fix`: mở lại `verify` (`reopen` ghi `CMT-n`); agent rà ghi thành `FIND-n`, rồi đi đường phát hiện (SP4c1).
   - `requirement` + `fix`: mở lại `plan` (`reopen` ghi `CMT-n`); thêm nguồn `Kind: person` có chữ của góp ý, người duyệt.
   - `reply`: agent soạn câu trả lời vào trường `Reply` của mục; người tự đăng lên PR.
   - `skip`: không làm gì thêm.
7. `CMT-n` chưa quyết, hay `fix` chưa đi xong, chặn cổng `CAP-deploy-01` (§5.2.1 bước 4). Góp ý tới sau khi người đã `confirm rollback` vẫn chặn; `next` nhắc người quyết.

### 5.6 `import` (SP3b §5.14)
1. `aw import <artifact> <file>` nhận `requirements`, `design`, `task-plan`. Từ chối, nêu lý do: `work-item` (dùng `aw start`, `aw source add`); `change` (mã nằm trên nhánh, dùng `--from`); `review-report` (phải do agent rà độc lập); `delivery`; `evidence/`, dấu duyệt, `state.json`.
2. Artifact đã có nội dung ngoài khung → từ chối (“đã có; sửa bằng `aw save` hoặc mở lại stage”). Nhập một artifact của stage đã xong thì cũng từ chối.
3. Quét secret file nhập như `aw comment`; có secret → từ chối.
4. Máy chép file (đã quét) vào `imports/<artifact>.md` của việc, commit. Gói của agent ở stage đó chỉ tới file này; agent chuyển sang khuôn và `aw save` như thường. Nháp đi qua kiểm, chấm, duyệt theo thứ tự luồng từ `plan`; không bỏ stage.
5. **Mã đã viết trên nhánh:** `aw start <tên> --target <nhánh đích> --from <nhánh>` tạo `aw/<tên>` tại đầu `<nhánh>`; `proposed_base` = `git merge-base <nhánh> origin/<Target>`, người xác nhận ở `plan`. Ở `implement`, mỗi task chạy cách chứng minh trên phiên bản hiện tại; file đổi ngoài task được khai ở `## Outside plan` (luật SP4b2 có sẵn).

### 5.7 Dữ liệu (sửa SP3a cùng lát)
- `delivery.md` (nhánh việc): `Release`† (`yes`, `no: <lý do>`), `Environment`, `## Rollback`. Không thêm trường.
- `delivery-result.md` (nhánh `aw-records`, máy ghi): `Merged version`, `Merge commit`, `Merged by`, `Released version` (để `none` tới SP6); **thêm** `Detected` (`fast-forward`, `merge-commit`, `content`), `Commit author` (tham khảo), `Mismatch` (khi §5.2.1 bước 7). `Merged by` = tên, email ở dấu `confirm rollback`.
- `aw-records`: máy tạo orphan khi chưa có (cục bộ và trên `origin`), ghi `docs/aw/<việc>/delivery-result.md` bằng worktree tạm của engine, commit, `git push origin aw-records`. Push hỏng → giữ commit cục bộ, báo; lần `next` sau đẩy lại. Việc chỉ xong khi đã đẩy được.
- `comments.md`: `## CMT-n` thêm `Reply` (agent ghi, khi `Decision: reply`).
- `imports/<artifact>.md`: file gốc đã quét, chỉ để agent đọc; không phải artifact, không tính phiên bản.
- `state.json`: bộ đếm `CMT`; `reopen` ghi `CMT-n` hay `sync` làm lý do (SP3b §5.5 cùng cơ chế); `proposed_base` sau `sync`.
- Sửa SP3a §5.4 (ba dòng trên) và §5.1 (`imports/`) trong cùng commit với spec này khi người duyệt.

### 5.8 Kiểm thử
- Sửa CI Windows trước (việc đầu tiên), để các test sau chạy được ba hệ điều hành.
- Unit test: nhận ra merge — fast-forward; `--no-ff`; merge commit mà cha là commit sau `C` chỉ đổi `docs/aw/`; squash; rebase; squash rồi có người sửa tiếp cùng file; file bị xoá; file lệch; chưa merge. `Merged by` lấy từ dấu, khác tác giả commit. Merge lệch phiên bản. Cổng `CAP-deploy-01` từng điều kiện. `Release` thiếu lý do; `yes` dừng; sửa `## Rollback` sau xác nhận. `sync --continue`: còn unmerged, còn dấu xung đột, thiếu khai, đủ. `comment`: secret, sửa nguyên văn, `fix` cho `question` bị từ chối. `import`: từng loại bị từ chối, đã có, secret. `aw-records`: tạo lần đầu, push hỏng rồi đẩy lại.
- Repo mẫu có `origin` là repo trần cục bộ; kịch bản đầu cuối:
  1. `deploy` không phát hành: đặt `Release`, xác nhận, `git merge` (fast-forward), `next` ghi `aw-records`, việc xong.
  2. Người merge bằng squash; sau đó có commit khác sửa cùng file: máy nhận ra qua (b).
  3. Nhánh đích đi tiếp trước khi rà: `verify` đòi `sync`; `sync` không xung đột; `sync` xung đột có khai → `plan` mở lại; xung đột không khai → `--continue` từ chối.
  4. `comment` có secret → từ chối; `comment` bình thường → `CMT-n`; `fix` `code` → `verify` mở lại; góp ý tới sau `confirm rollback` chặn merge.
  5. `import requirements` → agent chuyển, đi đủ kiểm; `import review-report` → từ chối.
  6. `start --from` một nhánh có sẵn → `Base` là chỗ rẽ.
- Repo thật: người thử `sync`, `comment` và một lần merge thật trên repo có nhánh đích và `origin` thật.

### 5.9 Invariant và capability
| Luật | Nơi giữ |
|---|---|
| CAP-deploy-01 | cổng §5.2.1 bước 4; kiểm lại khi nhận ra merge (§5.2.1 bước 7) |
| CAP-deploy-02 | **người**: máy chỉ bảo người merge, `Merged by` là người xác nhận. Agent vẫn có shell để tự chạy `git merge`/`git push`; chặn bằng hook là SP5. `deploy` không có lệnh `aw run` nào cho `git` (INV-017) |
| CAP-deploy-03 | `aw set head Release`, `aw confirm rollback` (§5.2.1 bước 3) |
| CAP-deploy-04 | phần không phát hành: §5.2.1 bước 6, `aw-records`; phần phát hành → SP6 |
| CAP-verify-19 | đã có (SP4c1); `sync` chỉ dẫn tới lượt rà mới |
| INV-001 | cổng §5.2.1 bước 4 đòi dấu báo cáo còn hiệu lực |
| INV-002, INV-007, INV-018 | đã giữ ở `verify` (SP4c1); cổng `deploy` chạy lại checker `verify` nên còn hiệu lực tới lúc merge |
| INV-005 | `delivery.md` dựng từ báo cáo hiện hành; báo cáo đổi thì dấu `confirm rollback` vẫn còn nhưng cổng chạy lại |
| INV-015 | `aw comment`, `aw import`, `delivery.md`, `delivery-result.md` qua quét secret |
| INV-017 | gói `deploy` và `sync` không cho agent lệnh ngoài danh sách; `aw sync` là lệnh của engine |

Luật khác của `deploy` không có ở đây là phần phát hành (SP6).

## 6. Để người làm quyết
Cấu trúc module, mã lỗi, câu chữ, tên trường JSON phụ, thứ tự mục trong `comments.md`, cách in danh sách file xung đột.

## 7. Quyết định của agent (người đọc lại khi duyệt)
1. Nhận ra merge theo ba đường (fast-forward, commit merge, so nội dung trong lịch sử) và so theo phiên bản thay đổi (§5.2.2). Cái giá: (b) có thể nhận nhầm khi một commit khác tình cờ có đúng nội dung các file của thay đổi; chấp nhận vì squash là đường thường.
2. `Merged by` là người `confirm rollback`, tác giả commit chỉ để tham khảo (§5.7). Cái giá: người merge thật khác người xác nhận thì bản ghi sai; người phải tự báo.
3. Kéo nhánh đích bằng `git merge --no-ff`, không rebase (§5.4). Lý do: SP3b §5.12.
4. Nhánh đích lấy từ `Target` của việc, remote chỉ `origin` (§3). Cái giá: repo dùng remote tên khác chưa chạy được.
5. Mỗi `aw comment` một góp ý; máy ghi nguyên văn, agent điền trường (§5.5). Cái giá: dán nhiều góp ý phải chạy nhiều lần.
6. `delivery` không có `approve`; người `set Release` và `confirm rollback` (§5.1).
7. `Release: yes` dừng trước merge tới SP6 (D-107.8).
8. `CMT-n` chưa quyết chặn cổng merge, kể cả góp ý tới muộn (§5.5 bước 7). Cái giá: góp ý không cần sửa phải được `skip` kèm lý do.
9. Kiểm nhánh việc chứa nhánh đích cả trước khi rà (§5.3); mất mạng thì dùng ref đã có, không chặn.
10. `sync` xong thì chỉ `plan` chạy tới khi `Base` mới được duyệt (§5.4 bước 4).
11. `import` chỉ nhận `requirements`, `design`, `task-plan`; mã có sẵn đi qua `start --from` (§5.6). File gốc giữ ở `imports/`.
12. `aw-records` làm ở lát này; việc chỉ xong khi đã đẩy được (§5.7). Cái giá: không có quyền đẩy thì việc không xong.

## 8. Xong SP4c2 khi
- Người duyệt spec (kèm phần sửa SP3a §5.1, §5.4) và plan.
- CI Windows xanh; §1 và §5.8 đạt trên CI ba hệ điều hành; không luật nào của `deploy`, `sync`, `comment`, `import` còn “chưa làm” trừ phần SP6 và phần hook của `CAP-deploy-02` (SP5).
- Chặng repo thật đã chạy (`sync`, `comment`, một lần merge), kết quả ghi vào plan.
