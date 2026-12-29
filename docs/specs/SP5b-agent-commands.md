# SP5b — Claude Code chấm và rà qua lệnh của lời khai (`tools/agent/claude.py`)

Trạng thái: **đã duyệt** (D-195: người chọn bốn phương án khuyến nghị và uỷ quyền agent làm thẳng qua nhánh và CI).
Nền: SP5a (adapter Claude Code: `aw guard`, hook, lệnh `/aw-*`), SP3b §5.6, SP3c §5.2 (`Agent commands`), SP4c1 §5.4,
D-186, D-194.

## 1. Mục tiêu và vì sao

Lời khai của repo engine, và của mọi repo dùng `aw`, ghi `Judge: none`, `Judge isolated: none`, `Review: none`. Nên ở
mỗi lượt chấm và mỗi lượt rà, `aw next` dừng ở bước `session` và bảo người mở phiên mới: trong việc
`2026-12-19-ghi-ket-qua-merge-khi-cong-khai-dong` (D-191) là khoảng mười phiên mở tay. Engine đã chạy được ba lệnh đó từ
lời khai (SP3b §5.6, SP4c1 §5.4: `judge.execute`, `reviewer.run`); thiếu một lệnh thật cho Claude Code.

Xong lát này: khai xong ba dòng, `aw next` tự chạy lượt chấm và lượt rà; người không còn mở phiên; lệnh hỏng thì engine
quay về cách mở phiên tay như cũ.

Không mục tiêu: đổi lõi engine (`src/`); agent khác ngoài Claude Code; chữ ký hay chứng thực kết quả của agent chấm;
đổi cổng "(chỉ người)".

## 2. Brainstorm (người chọn ở D-195)

1. **Đường làm.** (a) *làm thẳng qua nhánh và CI*: ba lệnh là một script ở `tools/agent/`, không phải mã production theo
   lời khai (`src/**`) — **chọn**; (b) qua vòng engine, `aw adapter claude` tự sinh ba lệnh (đổi `src/`, khoảng 12–15
   lệnh của người); (c) để sau.
2. **Công cụ của lệnh chấm và lệnh rà.** (a) *đọc file và bốn lệnh git đọc* — **chọn**; (b) chỉ đọc file, không git
   (không kiểm được "đạt cả ở điểm xuất phát"). `Judge isolated` không có công cụ nào.
3. **Mô hình.** (a) *mặc định của người dùng trong Claude Code* — **chọn**; (b) cố định `sonnet`; (c) cố định `opus`.
4. **FIND-21, FIND-22 của D-191** (nói đúng về lệnh `Judge` qua cổng): (a) *gộp vào* — **chọn**; (b) để riêng.

Đo trước khi hỏi (2026-12-22, Claude Code 2.1.353, thư mục thử ngoài repo): `claude -p` nhận gói từ stdin; với
`--tools "Read"` không sửa được file; với `--allowedTools "Bash(git show *)" "Bash(git log *)" "Bash(git diff *)"` thì
`git show` chạy, còn `git commit` và `rm` bị chặn và mô hình không tìm cách khác; `--json-schema` ép đúng khuôn (không
có nó, mô hình hay tự thêm trường ngoài khuôn); một việc nhỏ xong trong 7–11 giây, khoảng 0,007 USD một lần. Với script
hoàn chỉnh: chế độ có công cụ phán `fail` kèm con trỏ đúng dòng trong 11 giây; chế độ không công cụ thành thật trả
`fail` không con trỏ vì gói không chứa mã, trong 9 giây; cây và `HEAD` y nguyên. Chạy thử bảy lệnh với đúng cờ của
script: `git cat-file`, `git rev-parse`, `git branch --show-current` cũng chạy (Claude Code tự cho lệnh nó biết là chỉ
đọc, ngoài các mẫu được phép trước), `git ls-tree` bị chặn vì cần duyệt; lượt rà với `claude` thật trả đúng hình sau
20 giây.

## 3. Thiết kế

- **Một script, ba chế độ:** `python3 tools/agent/claude.py judge | judge-isolated | review`; gói ở stdin, kết quả ở
  stdout, chạy trong thư mục gốc của cây việc (như engine chạy mọi lệnh chấm). Chỉ dùng thư viện chuẩn: repo khác chép
  file này, như các mẫu ở `tools/signals/`.
- **Lời khai:** ba dòng `- Judge: \`python3 tools/agent/claude.py judge\``, `- Judge isolated: \`… judge-isolated\``,
  `- Review: \`… review\``. Đổi lời khai thì người duyệt lại ở nhánh đích, như mọi phần khác.
- **Cờ của `claude`:** `-p --output-format json --json-schema <khuôn> --strict-mcp-config --no-session-persistence
  --tools <Read,Grep,Glob,Bash, hay rỗng> --allowedTools <năm mẫu của bốn lệnh git đọc>`. Không `--model`, không
  `--bare`, không cờ nào nới quyền. Khi cây việc có hook của adapter (`.claude/settings.local.json` do `aw start` ghi),
  nạp tường minh bằng `--settings`, để `aw guard` chạy kể cả khi Claude Code chưa tin thư mục đó: hai lớp bảo vệ, cờ và
  hook. Ở bước `session` hook cho đúng bốn lệnh git đó (SP5a: `WAITING` không có `session`). Ngoài các mẫu được
  phép trước, Claude Code tự chạy lệnh nó biết là chỉ đọc (`git cat-file`, `git rev-parse`); lệnh khác thì nó hỏi, mà
  `-p` không ai duyệt, nên lệnh đổi gì cũng không chạy.
- **Khuôn:** `--json-schema` đúng hình engine đọc (`format`, `capabilities[{id, verdict, pointers, note}]`,
  `findings[{pointer, note}]`; `review` thêm `report`), không nhận thuộc tính thêm; script tự kiểm lại bằng `check`,
  không tin cờ của một phiên bản CLI nào. Từ D-197: `check` còn kiểm dạng con trỏ theo ngữ pháp của engine và "phán
  `pass` phải có con trỏ"; sai thì hỏi lại một lần kèm lý do, với `doc:` kể ra đúng các tiêu đề khớp; ghi chú gửi mô
  hình nói sẵn các dạng. Engine vẫn quyết con trỏ có giải được không.
  Từ D-201: ở `review`, mô hình **không** viết báo cáo (D-198, D-199: bảy lần hỏi thật trước đó không lần nào engine nhận
  được báo cáo mô hình viết lại từ khung). `--json-schema` của `review` nhận phần điền: `merge`, `findings_new[{title,
  level, location, requirement, items, text}]`, `tables{<tên bảng>: "<các dòng | a | b |>"}` cho năm bảng không phải của
  máy, `prose{"Performance impact"}`. Script lắp vào khung của gói bằng `fill`: giữ tiêu đề, các dòng đầu (chỉ đổi `Merge
  verdict`), mọi mục `## FIND-n` và ba bảng của máy; mục mới đánh số kế tiếp, đặt trước `## Verdicts`; `## Performance
  impact` viết cuối; engine nhận đúng đối tượng cũ (`format`, `report`, `capabilities`, `findings`). `fill` kiểm: mỗi dòng
  đúng số cột của tiêu đề; `Verdicts` mỗi `REQ-n` đúng một dòng với `met`/`partial`/`not-met`/`pending`; dòng được giữ
  (`Kept from` ≠ `none`) còn nguyên hoặc nằm ở `Not kept` kèm lý do, không dòng nào khác tự khai `Kept from`; phán `merge`
  thì không có `block`, mọi yêu cầu `met` hay `pending`, và có `Performance impact`. Chuẩn hoá thay mô hình: bỏ backtick
  và khoảng trắng quanh con trỏ, bỏ dấu cách sau `#` của neo `doc:`, lấy mã mục từ `requirement` viết tự do; `Not kept`
  chỉ giữ dòng của bốn bảng của agent. `frame_problem` vẫn chạy trên báo cáo đã lắp, làm hàng rào. Sai thì hỏi lại một
  lần kèm lý do, và in ra stderr lý do lần 1 bị bỏ. Từ D-204: `fill` còn kiểm ba luật máy của `verify` trước khi
  trả — phán `met` cần con trỏ `test:`, phán `pending` cần mã `Q-n` ở cột `Questions`, mỗi dòng `Behaviour changes`
  cần con trỏ — và đổi `;` giữa hai con trỏ thành `,` (engine chỉ cắt theo dấu phẩy). Engine vẫn kiểm khuôn như
  trước.
- **Hai lần tối đa:** lần đầu quá 60% ngân sách hoặc sai khuôn thì hỏi lại một lần, kèm lý do. Ngân sách: 540 giây cho
  lượt chấm (engine chờ 600), 3300 giây cho lượt rà (engine chờ 3600). Quá giờ, sập, hay sai khuôn hai lần: không in gì
  ra stdout, lý do ra stderr, thoát 1; engine quay về bước `session` như khi không khai lệnh. Từ D-226 engine giữ phần cuối của
  stderr đó trong log chẩn đoán, sau khi quét secret; nó không in ra và không vào hồ sơ của việc.
- **Ghi chú đè lên gói:** gói kết thúc bằng hướng dẫn cho phiên mở tay (ghi file kết quả rồi `aw save`); script nối thêm
  một ghi chú bảo bỏ các câu đó: không ghi file, không chạy `aw`, chỉ in một khối json.
- **Biến môi trường:** `AW_CLAUDE` (đường dẫn `claude` khác), `AW_CLAUDE_BUDGET` (ngân sách giây; cho test và máy chậm).
  Biến của một phiên Claude Code bên ngoài (`CLAUDECODE`, `CLAUDE_CODE_PLUGIN_DIRS`, `CLAUDE_CODE_ENTRYPOINT`,
  `CLAUDE_CODE_SSE_PORT`) không truyền xuống; biến đăng nhập giữ nguyên.
- **Điều người phải làm:** `claude` trong `PATH` và đã đăng nhập. Đăng nhập nhập tay có thể hết hạn giữa chừng (Claude
  Code cảnh báo và bảo chạy `claude setup-token` cho việc chạy không cần người); hết hạn thì lệnh gãy và `aw next` quay
  lại bảo mở phiên.

## 4. Kiểm

- `tests/engine/test_agent_claude.py` (14 test, với một `claude` giả trả lời theo ý test): engine thật chạy lệnh thật
  (`judge.execute` rồi `judge.parse_result`; `reviewer._answer`); cờ từng chế độ; gói và ghi chú; sai khuôn hỏi lại một
  lần; hai lần sai thì stdout rỗng và lý do ra stderr; quá giờ thì dừng và không bịa kết quả; nạp hook khi có; không kế
  thừa phiên bên ngoài; thiếu gói, thiếu `claude`, chế độ lạ.
- Phép thử thật (POC) ở mục 2. Phép thử trong vòng engine là việc engine kế, sau khi người `aw approve declaration`.
- FIND-22: dòng nhập `_merge_on_target` dời vào trong test dùng nó, để các test "cổng giữ nguyên" nhập được ở điểm xuất
  phát. FIND-21: test của REQ-2 ghi lại cả lượt chấm chạy qua `judge.execute` và khẳng định chỉ có lượt chấm của
  `operate`; spec SP4d4 §5 nói rõ lượt chấm đó.

## 5. Điều agent tự đặt (người đọc lại)

1. Một script ba chế độ, thay vì ba file.
2. Hỏi lại nhiều nhất một lần; 60% ngân sách cho lần đầu.
3. Nạp hook bằng `--settings` khi cây việc có hook.
4. Cả ba chế độ in một khối ```json (lượt rà nhận cả JSON trần, nhưng một hình thì test một chỗ).
5. `AW_CLAUDE_BUDGET` để test chạy nhanh; ngoài test không cần đặt.

## 6. Xong SP5b khi

- Lời khai của repo engine khai ba lệnh và được người duyệt.
- Một việc engine đi trọn với các lượt chấm và lượt rà do lệnh chạy, không mở phiên tay; kết quả ghi ở một mục D mới.
- Lần chạy thật đầu tiên (2026-12-22, việc `2026-12-22-sua-can-bao-qua-cong-va-thong-diep-xac-nhan`): lệnh chạy và
  engine đọc được kết quả, nhưng phiên chấm viết con trỏ sai dạng và engine ghi kết quả đó rồi kẹt lượt chấm — sửa ở
  D-197 (engine kiểm trước khi ghi; wrapper kiểm dạng con trỏ).
- Lần chạy thật đầu của lệnh rà (cùng việc): ba lần chạy, không lần nào giữ được khung (hai lần viết báo cáo theo
  khuôn riêng, một lần thêm phần lạ); phiên tay rà được, nhưng engine chạy lại lệnh ở mỗi `aw next` dù phiên đã
  phán, tới `stuck` — sửa ở D-199. Thử thật sau bản sửa trên cùng gói (khung rỗng): bốn lần hỏi, không lần nào
  mở báo cáo bằng khung — việc kế: mô hình chỉ trả phần điền dạng cấu trúc, wrapper lắp vào khung (D-199).
