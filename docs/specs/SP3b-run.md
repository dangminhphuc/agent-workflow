# SP3b — Vòng chạy

Trạng thái: **đã duyệt** (D-081), sửa theo D-084, D-088, D-098, D-108. Quyết định nền: D-067, D-069…D-072, D-079, D-080
(`docs/decisions.md`). Luật của quy trình: `interface/`. Dữ liệu: `docs/specs/SP3a-data.md`.

## 1. Mục tiêu và vì sao

SP3a nói dữ liệu nằm đâu. Spec này nói ai làm gì với nó theo thứ tự nào: việc bắt đầu thế nào, bước kế tiếp là gì,
khi nào dừng chờ người, làm lại và tiếp tục ra sao. Thiếu nó thì mỗi agent tự đoán thứ tự, người không biết việc đang
ở đâu, và các luật cần vòng chạy (chấm, quyền, bằng chứng) không ai giữ.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- Phiên mới của bất cứ agent nào làm tiếp được chỉ từ file trong repo.
- Mỗi lần dừng, người thấy đủ thứ cần quyết trong một gói; giữa hai lần dừng agent tự chạy.
- Thứ tự và điều kiện xong do máy quyết, không do agent nhớ.

Không mục tiêu: định dạng lời khai, giá trị mặc định, cài đặt, tri thức bền vững (`docs/specs/SP3c-repo.md`); hiện thực lệnh, bộ quét (SP4);
hook, lệnh gõ trong chat, tự kéo góp ý PR (SP5); việc nhỏ đi đường ngắn (vấn đề 1, để sau).

Phản mục tiêu:
- Người phải nhớ lệnh nào chạy sau lệnh nào.
- Công đã làm mất vì đứt phiên hay vì một câu trả lời đến muộn.
- Agent lặp mãi trên một chỗ đỏ mà không ai biết.

## 3. Ràng buộc
Như spec 3a §3. Agent không có hook, không có subagent vẫn chạy được (D-004, D-071).

## 4. Phương án

Ai lái vòng chạy:

| Phương án | Cách chạy | Được | Mất |
|---|---|---|---|
| **A — chọn** | agent hỏi `aw next`, làm, lưu, lặp; dừng khi cần người | một đường, mọi agent, người chỉnh hướng được trong chat | duyệt xong người nhắn agent “tiếp” |
| B | tiến trình `aw` tự khởi agent không giao diện cho từng bước | tự chạy tiếp, máy giữ chặt ngữ cảnh và quyền | cần agent chạy bằng lệnh; khó chen vào |
| C | A, và duyệt xong máy tự khởi agent nếu repo khai lệnh | được cả hai | hai đường phải làm và thử |

Người chọn A (D-079): một đường đơn giản nhất; chữ “tiếp” được coi là đạt D-070.

## 5. Thiết kế

Tên lệnh là tên tạm; SP4 chốt.

### 5.1 Lệnh

| Ai gọi | Lệnh | Làm gì |
|---|---|---|
| agent | `aw start <tên> --target <nhánh>` | tạo việc (§5.2) |
| agent | `aw next` | tính và trả một bước (§5.3) |
| agent | `aw save <file>` | đường lưu của spec 3a §5.8, rồi commit đúng file đó |
| agent | `aw task start` / `aw task done` | mở task kế (`task start TSK-n`: mở lại một task đã xong); commit mã, chạy cách chứng minh, ghi kết quả |
| agent | `aw repro test:<file>::<tên>`, `aw exception add <mục> <lý do>` | khai test tái hiện; đề nghị ngoại lệ (`docs/specs/SP4b2-implement.md` §5.2) |
| người | `aw task record TSK-n`, `aw approve touched` | bản ghi kiểm tay; duyệt riêng phần lời khai, file hàng rào bị đụng (`docs/specs/SP4b2-implement.md` §5.2) |
| agent | `aw run -- <lệnh>` | chạy lệnh trong danh sách của stage (§5.9) |
| agent | `aw reopen <stage> --because <mã> <lý do>` | xin quay lại một stage trước (§5.7) |
| agent | `aw sync` | merge đầu nhánh đích vào nhánh việc (§5.12) |
| người | `aw show` | in gói đang chờ (§5.5) |
| người | `aw approve` `answer` `confirm` `set` `reject` | đóng dấu (spec 3a §5.7) |
| người | `aw accept`, `aw read-sensitive` | ghi lời chấp nhận; ghi người đã đọc mã nhạy cảm (`docs/specs/SP4c1-verify.md` §5.1) |
| người | `aw choose DEC-n` | việc `high`: chọn phương án và ghi lý do (`docs/specs/SP4b1-design-breakdown.md` §5.2) |
| agent | `aw redo add <mã> <lý do>` | thêm mục vào danh sách làm lại (§5.7) |
| người | `aw reopen`, `aw continue`, `aw comment` | mở lại; cho chạy tiếp sau trần lỗi; đưa góp ý PR vào |
| người | `aw source add <việc>` | người gõ lời của mình; máy quét, che và ghi thành nguồn `Kind: person` (spec 3a §5.4) |
| người | `aw init`, `aw approve declaration` | cài lần đầu; duyệt lời khai (`docs/specs/SP3c-repo.md` §5.5, §5.6) |
| ai cũng được | `aw declaration check`, `aw knowledge <đường dẫn…>` | kiểm khuôn lời khai; liệt kê tri thức liên quan (`docs/specs/SP3c-repo.md` §5.7) |
| ai cũng được | `aw status` | mọi việc đang mở, stage, đang chờ ai, chờ gì |
| ai cũng được | `aw log export [--full]` | gom log chẩn đoán của máy này thành một file (`docs/specs/SP11-log-chan-doan.md`) |

### 5.2 Bắt đầu việc, nhánh, worktree
- `aw start` lấy đầu nhánh đích làm điểm xuất phát đề xuất, tạo nhánh `aw/<tên việc>` và worktree ở
  `<thư mục repo>.aw/<tên việc>` (ngoài repo), thêm `.aw/` vào `.git/info/exclude`. In thời điểm fetch cuối.
- Điểm xuất phát và nhánh đích chỉ chốt khi người duyệt xác nhận work item (CAP-plan-03).
- Repo chưa có commit: điểm xuất phát `none`.
- Lệnh của một việc chỉ chạy trong worktree của nó; chạy chỗ khác thì từ chối và chỉ đường. Sau merge, bước của
  `deploy` và `operate` ghi nhánh ghi chép, không cần worktree.
- `aw status` đọc gộp: nhánh đích, nhánh `aw/*`, nhánh `aw-records`.

### 5.3 `aw next`: trạng thái và bước kế

Không lưu trường “stage hiện tại”. Mỗi lần gọi, máy tính từ file và dấu duyệt: **stage đầu tiên chưa xong** theo thứ
tự luồng, bỏ stage mà loại việc bỏ hay `requirements` đã duyệt việc bỏ; yêu cầu mở lại (§5.7) đứng trước. Stage xong
theo đúng ba bước ở “Khi nào một stage xong”. Riêng: báo cáo rà đã xác nhận cho `do-not-merge`, hay người chọn sửa một
phát hiện, mà phát hiện chưa có task, thì stage kế là `breakdown` (INV-003).

| Bước trả về | Nghĩa | Agent làm |
|---|---|---|
| `work` | viết hay sửa artifact, làm task | làm theo gói (§5.4), lưu, gọi `next` |
| `fix` | máy hay agent chấm báo không đạt | sửa theo danh sách lỗi |
| `human` | cần người | in gói (§5.5) và dừng; người làm xong nhắn “tiếp” |
| `session` | cần agent khác mà máy không khởi được | bảo người mở phiên mới (§5.6), dừng |
| `stuck` | quá trần lỗi (§5.8) | nói đã thử gì, dừng |
| `done` | không còn gì | báo xong |

Máy tự chạy trong `next` những gì không cần agent đang làm: kiểm của máy, khởi agent chấm.

### 5.4 Gói cho agent
Gói `work` và `fix` gồm đúng những thứ của bước đó, lấy từ `contract.json` đóng trong engine:
- định nghĩa stage, capability, invariant phải đúng và được báo sớm (đã lọc theo loại việc), `Not in this stage`;
- quyền của stage; hai nguyên tắc nội dung không tin cậy, đoạn nguồn `untrusted` được đánh dấu;
- tài liệu theo stage của lời khai; ở `implement` và gói rà thêm quy ước; tri thức liên quan (`docs/specs/SP3c-repo.md` §5.6, §5.7);
- đường dẫn input, khung trống của output, danh sách làm lại (§5.7), lời từ chối của người duyệt.

Máy ghi `built_from` lúc phát gói (spec 3a §5.9). Agent không phải đọc `interface/`.

### 5.5 Gói cho người
`aw show` in một gói: câu hỏi phải trả lời, artifact phải duyệt, điều phải xác nhận riêng, và lệnh cho từng cái.
- Yêu cầu hiện cạnh đoạn nguồn nó trỏ tới, đoạn `untrusted` được ghi rõ; lời báo hiện kèm đoạn.
- Duyệt lại chỉ hiện khúc đổi và danh sách làm lại / giữ nguyên (D-069).
- Kết quả chấm hiện kèm; thứ chưa đạt không được trình.

| Stage | Các lần dừng (việc thường) | Thêm khi |
|---|---|---|
| `plan` | xác nhận work item | |
| `require` | trả lời câu `blocking`; rồi duyệt yêu cầu | |
| `design` | duyệt từng quyết định và thiết kế | `high`: chọn phương án; giữ hay đổi sau phản biện; duyệt |
| `breakdown` | — | task vượt ngưỡng |
| `implement` | — | phụ thuộc mới, ngoại lệ (gom ở cuối) |
| `verify` | xác nhận báo cáo, chấp nhận | người đọc mã nhạy cảm, ngoại lệ, lời khai, hàng rào |
| `deploy` | quyết phát hành, đường lui, merge | |
| `operate` | đặt khoảng theo dõi, quyết từng mục | |

### 5.6 Chấm, rà, và phiên mới
- Agent chấm (D-071): máy dựng gói chấm, khởi lệnh chấm khai trong lời khai, kiểm file kết quả rồi lưu. Mỗi stage một
  lượt; `CAP-require-09` một lượt riêng bằng lệnh `Judge isolated`, gói chứa sẵn chữ các đoạn `untrusted`. Việc agent chấm không có công cụ do cấu
  hình lệnh chấm bảo đảm; máy không kiểm được.
- Agent rà ở `verify`: máy khởi bằng lệnh `Review` của lời khai; lệnh trả báo cáo, máy lưu
  (`docs/specs/SP4c1-verify.md` §5.4). Agent đọc tín hiệu ở `operate`: máy khởi bằng cùng lệnh; nó đi cùng vòng
  `next` / `save` trong phiên của nó. Capability `agent` của `verify` do chính nó phán, không có lượt chấm thêm.
- Không khai lệnh hay lệnh hỏng: bước `session`; người mở phiên mới và bảo agent làm gói đó. Máy không chứng minh được
  phiên đó mới; kết quả ghi là khởi bằng tay.
- Bản ghi kiểm tay “bởi agent khác” đi cùng đường này.
- Các stage còn lại được chạy liền trong một phiên; mở phiên mới lúc nào cũng được.
- Việc có nguồn `untrusted`: gói bước đầu của `implement` khuyên mở phiên mới, vì nội dung đó còn trong ngữ cảnh khi
  agent bắt đầu được chạy lệnh. Máy chỉ khuyên, không ép (D-079).

### 5.7 Quay lại và làm lại
Một cơ chế cho mọi đường quay lại. `reopen` ghi vào `state.json`: stage, mã gây ra (`Q-n`, `FIND-n`, `CMT-n`, `TSK-n`),
lý do, ai xin. Agent chỉ xin được quay **về trước**; nó không bỏ được yêu cầu mở lại. Mục mở lại đóng khi stage đó
xong lại, với dấu duyệt mới nếu artifact đã đổi. Stage không có output cần duyệt (`breakdown`) thì mục đóng khi một
output đổi phiên bản và stage xong (D-100).

| Tình huống | Cách vào |
|---|---|
| câu trả lời đến muộn, người đánh dấu “khác giả định” | `aw answer` tự mở lại `require` |
| phát hiện cần đổi quyết định, yêu cầu hay loại việc | `breakdown` xin mở lại `design`, `require`, `plan` |
| việc đã bỏ `design` mà cần một quyết định | mở lại `require` (bỏ dòng bỏ stage, duyệt lại), rồi `design` |
| `implement` cần đổi task, quyết định, yêu cầu | xin mở lại stage tương ứng |
| người muốn sửa thứ đã duyệt | `aw reopen` |

- Mở lại có hiệu lực ở lần `next` kế tiếp; việc đang lưu vẫn lưu được.
- Sau khi input được duyệt lại, máy tính danh sách làm lại theo liên kết (D-069): `DEC`, `DES`, `TSK`, test của yêu
  cầu. Agent chỉ thêm, kèm lý do. Người thấy danh sách làm lại / giữ nguyên trong gói duyệt lại. Task trong danh sách
  về trạng thái chưa xong; task khác giữ.
- Mục mới hay bị xoá: agent phải xét với thiết kế và kế hoạch rồi mới lưu được `built_from` mới.
- Phát hiện chỉ sửa mã: kế hoạch nối task, không mở lại gì.

### 5.8 Commit, tiếp tục, trần lỗi
- Mỗi lần lưu artifact, đóng dấu, ghi bằng chứng là một commit chỉ gồm thư mục việc. Mã do `aw task done` commit; agent
  không tự commit.
- Phiên mới gọi `next`. Task đang mở mà cây làm việc còn sửa dở thì gói nêu các file đó.
- Cùng một chỗ (cách chứng minh của một task, một kiểm của máy, một capability chấm) không đạt **3 lần liên tiếp** thì
  `stuck`. `aw continue` của người đặt lại bộ đếm, và thôi chờ phiên khác ở bước `session` (D-209). Số 3 là mặc định, lời khai đổi được (`Failure limit`), agent không đổi được.

### 5.9 Quyền (`INV-017`)
- Lệnh của dự án đi qua `aw run`: ngoài danh sách của stage thì từ chối; mọi lệnh chạy ghi vào `evidence/commands.json`.
- Quyền ghi: mỗi lần `next` và `save`, máy so cây làm việc với quyền ghi của stage; mã đổi ở stage không được ghi mã
  thì không đạt.
- Hook của harness (SP5) chặn trước các lệnh `shell`, `write`, `fetch` ngoài quyền của stage (`aw guard`, spec SP5a; D-122, D-155).
  Lệnh không qua `aw` chỉ còn có thể là `git` đọc (`status`, `diff`, `log`, `show`), mà đọc thì không tính, nên hook không ghi lệnh nào.
  Lệnh đã ghi ở `evidence/commands.json` mà ngoài quyền: lượt chạy stage không hợp lệ, chạy lại.
- **Giới hạn đã chấp nhận:** không có hook thì lệnh chạy thẳng, và truy cập mạng, không bị phát hiện.
- Lệnh `aw` của quy trình không tính là lệnh agent chạy (D-080); `aw run` thì lệnh dự án bên trong vẫn tính. Engine bảo
  đảm các lệnh `aw` khác không chạy gì do agent chỉ định: chỉ chạy lệnh đã khai trong lời khai đã duyệt và git. Lệnh chứng minh của task (`Proof`) do agent viết, nên
  `aw task done` chỉ chạy nó khi nó thuộc danh sách lệnh của `implement`.

### 5.10 `implement`
- Trước task đầu, máy chạy toàn bộ test và quét trên điểm xuất phát. Kết quả này dùng lại ở vòng sau khi điểm xuất
  phát, bộ quét và dữ liệu không đổi.
- `task done`: commit, đối chiếu file đổi với phần mã của task (ngoài thì đòi khai), chạy cách chứng minh trên commit
  đó.
- Task cuối xong: máy chạy toàn bộ test và quét một lần; agent chạy quét lúc nào cũng được nhưng không tính là bằng
  chứng. Mục chặn còn lại: agent sửa (nối hay mở lại task qua `breakdown` nếu cần) hoặc đề nghị ngoại lệ.

### 5.11 Bằng chứng
Máy ghi, gắn phiên bản thay đổi và commit; đổi phiên bản thì hết hiệu lực. Không ký. Tuỳ chọn cho CI:
`aw check --rerun` chạy lại test và quét trên commit đã rà và báo chỗ lệch. Giới hạn: không có CI thì agent cố ý ghi
giả là qua được, như dấu duyệt (spec 3a §5.7).

### 5.12 `deploy`, `operate`
- Agent soạn `delivery.md`; người chọn phát hành và xác nhận đường lui; máy kiểm `CAP-deploy-01` trên đầu nhánh việc;
  người merge bằng cách của họ; lần `next` sau máy nhận ra commit merge và ghi nhánh ghi chép. Agent không merge.
- **Nhánh đích đi tiếp (D-080).** Nhánh việc phải chứa đầu nhánh đích; máy kiểm trước khi bắt đầu rà (để khỏi rà hai
  lần) và trước khi merge. Thiếu thì bước kế là `aw sync`:
  - máy fetch, merge (không rebase, để commit đã rà còn đọc được) đầu nhánh đích vào nhánh việc;
  - xung đột: agent giải, mỗi file giải được khai ở `Outside plan` với task cuối; máy hoàn tất merge;
  - mở lại `plan` với điểm xuất phát mới là đầu nhánh đích; người xác nhận, chỉ thấy phần đổi (từ D-241, máy tự dời khi nhánh đích không đụng gì của việc: SP17 §8);
  - máy chạy lại test và quét trên điểm xuất phát mới và trên thay đổi; agent xét điểm xuất phát mới với thiết kế và kế
    hoạch, thêm vào danh sách làm lại nếu cần; rà phần đổi (D-076).
  - Cái giá: repo đông người lặp vòng này thường xuyên. Phần khác giữa hai lượt rà gồm cả thay đổi từ nhánh đích, nên
    lời chấp nhận cũ thường không giữ được khi những thay đổi đó đổi hành vi (CAP-verify-19).
- `operate`: người đặt khoảng theo dõi; mục thành việc mới thì `aw start` với nguồn trỏ về `OPS-n`.

### 5.13 Góp ý PR (D-067)
Người đưa chữ vào bằng `aw comment`; agent ghi `comments.md`; người quyết từng mục.
- `code`, quyết `fix`: mở lại `verify`; agent rà ghi thành phát hiện, rồi đi đường phát hiện.
- `requirement`, quyết `fix`: mở lại `plan`, thêm nguồn là lời người duyệt.
- `question` / `reply`: agent soạn câu trả lời, người tự đăng.

PR do người mở; mở nháp trước khi rà để gom góp ý một vòng là lời khuyên, không bắt.

### 5.14 Vào giữa chừng
`aw import <artifact> <file>`: agent chuyển nội dung vào khung thành nháp, rồi kiểm, chấm, duyệt như thường, theo thứ
tự luồng từ `plan` (artifact có sẵn chỉ làm stage đó nhanh hơn, không bỏ stage). Mã đã viết trên nhánh: điểm xuất phát
là chỗ rẽ, người xác nhận; mỗi task chạy cách chứng minh trên phiên bản hiện tại; file đổi ngoài task được khai. Bằng
chứng và dấu duyệt không nhập được.

### 5.15 Dữ liệu thêm so với spec 3a
- `state.json`: `reopen` (các yêu cầu mở lại), `redo` (danh sách làm lại, lý do agent thêm), `failures` (bộ đếm).
- `evidence/commands.json`: stage, lệnh, mã thoát, lúc nào.
- Dấu của câu trả lời `Q-n` ghi thêm `differs: yes|no`.

Các mục này đã đưa vào spec 3a (D-081).

## 6. Để người làm (SP4) quyết
Tên lệnh và tham số; chữ in của gói; cách khởi và giới hạn thời gian của lệnh chấm, lệnh rà; cách nhận ra commit merge
(gồm squash); đụng nhau khi đẩy `aw-records`; hai phiên cùng làm một worktree.

## 7. Quyết định của agent (người đọc lại khi duyệt)
Người chọn A và các hướng B2–B10 (D-079). Agent tự đặt:
1. `aw` commit mã; agent không tự commit (§5.8).
2. Một cơ chế `reopen` cho mọi đường quay lại; agent chỉ xin quay về trước (§5.7).
3. Quét một lần sau task cuối, không quét từng task; kết quả trên điểm xuất phát dùng lại (§5.10).
4. Kiểm quyền ghi bằng cách so cây làm việc (§5.9).
5. Danh sách làm lại hiện trong gói duyệt lại, không thành một lần dừng riêng (§5.7).
6. Vào giữa chừng không bỏ stage nào (§5.14).
7. Tên nhánh `aw/<việc>`, worktree `<repo>.aw/<việc>`, `.aw/` vào `.git/info/exclude` (§5.2).
8. Đồng bộ nhánh đích bằng merge, kiểm cả trước khi rà; agent giải xung đột và khai file đã giải (§5.12).

## 8. Xong SP3b khi
- Người duyệt spec này và chữ sửa `interface/` theo D-080.
- Spec 3a được sửa theo §5.15.
- Các mục “Chuyển cho SP3” thuộc vòng chạy đều có chỗ: tuyên bố xong và khởi động stage (§5.3), câu trả lời muộn và
  làm lại (§5.7), trần lỗi (§5.8), quét (§5.10), vào giữa chừng (§5.14), worktree (§5.2), bỏ `design` rồi cần (§5.7).
