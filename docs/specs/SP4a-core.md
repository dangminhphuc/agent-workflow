# SP4a — Nền engine: `aw`, lõi dữ liệu, `plan`, `require`

Trạng thái: **đã duyệt** (D-088). Quyết định nền: D-007, D-086, D-087 (`docs/decisions.md`). Luật của quy trình: `interface/`.
Dữ liệu: `docs/specs/SP3a-data.md`. Vòng chạy: `docs/specs/SP3b-run.md`. Repo đích: `docs/specs/SP3c-repo.md`.

## 1. Mục tiêu và vì sao

Ba spec SP3 chưa được thử bằng mã nào. Lát này dựng engine chạy được từ đầu tới cuối một đoạn ngắn: cài `aw` vào
repo, đưa một việc qua `plan` và `require` tới khi người duyệt. Chỗ nào spec SP3 không làm được sẽ lộ ra khi sửa còn
rẻ, và các lát sau chỉ việc thêm stage vào khung đã chạy.

**Xong lát này** nghĩa là: trên repo mẫu, ở Linux, macOS, Windows, bản `.pyz` đi được `init` → duyệt lời khai →
`start` → `plan` được duyệt → `require` được duyệt → `next` nói `design` chưa làm.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- Agent bất kỳ chỉ cần chạy lệnh và đọc chữ là làm đúng thứ tự.
- Mọi luật của `plan`, `require` được giữ bởi máy, agent chấm hay dấu của người, đúng như `Judged by`.
- Thêm một stage ở lát sau không phải viết lại bộ đọc, đường lưu hay vòng chạy.

Không mục tiêu: `design` trở đi; `task`, `run`, `sync`, `comment`, `import`, `knowledge`; quét SAST, SCA, IaC,
container; wrapper và phát hành (4d); chữ ký dấu duyệt (4d); nhánh `aw-records`; hook (SP5).

Phản mục tiêu:
- Luật chưa hiện thực mà vẫn tính là đạt.
- Một đường tắt cho test mà agent cũng dùng được.
- Bộ đọc lặng lẽ bỏ qua chỗ sai khuôn.

## 3. Ràng buộc
- Python ≥ 3.9, chỉ thư viện chuẩn; engine kiểm phiên bản Python lúc khởi động (D-007). Cần `git`.
- `mypy --strict`; unit test từng thành phần.
- Trình biên dịch SP2 giữ nguyên hành vi.

## 4. Phương án

| Mã | Chọn | Đã loại, và vì sao |
|---|---|---|
| E1 | cắt SP4 theo lát dọc | theo lớp: tới cuối mới chạy được một việc |
| E3 | quét secret viết trong engine | engine tải công cụ ngoài: thêm thứ phải ghim và kiểm |
| E4 | phần chưa làm thì chặn | cho qua kèm cảnh báo: thành thói quen bỏ qua |
| F1 | đủ lệnh cho `plan`, `require`, gồm chấm bằng agent | hoãn chấm: hai stage không thể xong đúng luật |
| F2 | sổ đăng ký checker đối chiếu hợp đồng | viết checker rời: sót luật không ai thấy |
| F3 | khai khuôn artifact một lần | bộ đọc riêng từng loại: khung trống và luật kiểm lệch nhau |
| F4 | đầu ra chữ, `--json` cho `next`, `status` | chỉ JSON: agent đọc chữ tốt hơn và người cũng đọc |
| F5 | lệnh của người đòi terminal thật, không cờ bỏ qua | biến môi trường cho test: agent đặt được |
| F6 | quét theo mẫu chắc, không cho bỏ qua | cho đánh dấu báo nhầm: `INV-015` cấm tắt |
| F7 | chữ ký hoãn sang 4d, bật sớm thì chặn | làm ngay: chưa cần để thử khung |

## 5. Thiết kế

### 5.1 Gói và thành phần

Package mới `src/aw/`, cạnh `aw_compiler` (E7). Mỗi thành phần thử được riêng:

| Thành phần | Việc | Dựa vào |
|---|---|---|
| contract | nạp hợp đồng máy đóng trong `.pyz` (chạy từ mã nguồn thì biên dịch từ `interface/`) | trình biên dịch |
| formats | khai khuôn từng loại file; đọc, kiểm, sinh khung | bộ đọc Markdown |
| git | mọi lệnh git | — |
| secrets | quét secret, che dữ liệu cá nhân | — |
| store | chuẩn hoá, dấu vân tay, đường lưu, `state.json`, commit | formats, secrets, git |
| declaration | `aw/repo.md`: đọc ở điểm xuất phát, dấu theo phần | formats, store |
| approvals | dấu duyệt, trường của người | store, console |
| pointers | giải con trỏ | formats, git |
| checks | sổ đăng ký checker | các thành phần trên |
| judge | dựng gói chấm, chạy lệnh, nhận kết quả | declaration, pointers |
| loop | trạng thái, bước kế, mở lại, bộ đếm lỗi | checks, judge, approvals |
| console | đọc và in với người ở terminal | — |
| cli | lệnh, gói in ra | loop |

- **Một bộ đọc Markdown** cho cả trình biên dịch và engine: bộ đọc hiện có được tách ra dùng chung và thêm loại khối
  trích (`>`). Khuôn của `interface/` không đổi; test của trình biên dịch giữ nguyên và đạt.
- `formats`: mỗi loại file khai một lần (trường đầu file, mục có mã, trường và giá trị, phần cố định, cột bảng, trường
  †). Lát này khai: `work-item.md`, `sources/<n>.md`, `requirements.md`, `open-questions.md`, `aw/repo.md`, và hình JSON
  của `state.json`, `approvals.json`, `judgements/`. Khuôn theo spec 3a §5, 3c §5.2.
- Dữ liệu lưu dùng đường dẫn kiểu `/` và LF trên mọi hệ điều hành.

### 5.2 Lệnh

| Ai | Lệnh | Ghi chú cho lát này |
|---|---|---|
| ai cũng được | `init` | §5.7 |
| ai cũng được | `declaration check` | chạy thử lệnh `test`, `e2e` chỉ khi người thêm cờ |
| người | `approve declaration` | |
| agent | `start <tên> --target <nhánh>` | spec 3b §5.2: nhánh, worktree |
| agent | `next` | trả `work`, `fix`, `human`, `session`, `stuck`, `done` |
| agent | `save <file>` | lưu nháp, hoặc nạp kết quả chấm làm tay |
| người | `source add <việc>` | gõ lời người duyệt; máy quét, che và ghi thành nguồn `Kind: person` |
| người | `show`, `approve`, `answer`, `confirm`, `set`, `reject` | spec 3a §5.7, 3b §5.5 |
| người, agent | `reopen` | agent chỉ xin quay về trước |
| người | `continue` | đặt lại bộ đếm lỗi; thôi chờ phiên khác (D-209) |
| ai cũng được | `status` | đọc nhánh đích và `aw/*` |

- Dòng đầu của `next`, `show`, `status` cố định: `step: <loại>` (`status` in một khối mỗi việc). `--json` cho `next`,
  `status`: `format`, `work`, `stage`, `step`, `items`; `next` có thêm `warnings` — những cảnh báo in dưới "Báo sớm
  (chưa chặn)" trong bản chữ.
- Mã thoát: `0` xong; `1` không đạt (sai khuôn, quét thấy secret, bị từ chối); `2` gọi lệnh sai.
- `next` tới stage chưa hiện thực: `step: done` không được dùng; trả lỗi nói rõ stage nào thuộc lát nào, mã thoát `1`.
- Lệnh của 3b, 3c chưa làm ở lát này: báo “chưa làm, thuộc lát …”, mã thoát `1`.
- Thông báo tiếng Việt; heading, tên trường, mã, giá trị tiếng Anh.

### 5.3 Giữ luật: sổ đăng ký

Mỗi mã capability `machine` và mỗi invariant trong `contract.json` ứng với **đúng một**: checker, hoặc dòng “chưa
làm, lát X”. Một test đối chiếu hai chiều; thiếu hay thừa mã thì CI đỏ. Stage chạy tới dòng “chưa làm” thì không xong.

| Luật | Cách giữ ở lát này |
|---|---|
| CAP-plan-01 | loại việc có trong hợp đồng; `Base` là commit có thật hoặc `none` (chỉ khi repo chưa có mã); `Target` là nhánh có thật |
| CAP-plan-04 | mỗi nguồn trong bảng có file, ít nhất một đoạn, nhãn trong tập |
| CAP-plan-05 | nguồn đã nằm trong dấu duyệt `work-item` gần nhất có dấu vân tay không đổi, không bị xoá |
| CAP-plan-06 | mã đoạn liên tục; dấu che đúng dạng; đoạn bị bỏ còn mã |
| CAP-plan-07 | sau khi lưu không còn chỗ khớp mẫu hay `{{pii:` |
| CAP-plan-08 | mỗi `[redacted: secret]` có `NOTICE-n` trỏ tới; đường lưu tự thêm |
| CAP-require-01 | mỗi `REQ` có con trỏ giải được tới đoạn hay `Q-n`, và ít nhất một tiêu chí |
| CAP-require-03 | mỗi `Q` có giả định, mức; câu `blocking` có dấu trả lời còn hiệu lực |
| CAP-require-06 | mỗi đoạn nguồn được `REQ` trỏ tới hoặc nằm ở `Out of scope` kèm lý do |
| CAP-require-07, 10, 12 | trường và giá trị theo spec 3a; điều kiện theo mức rủi ro, loại việc |
| capability `human` | dấu hay trường † tương ứng còn khớp nội dung (CAP-plan-03; CAP-require-04, 11) |
| capability `agent` | kết quả chấm hiện hành (§5.5) |
| INV-001 | dấu `approve` khớp nội dung |
| INV-009 | chỉ báo ở `require` với `refactor`, `perf`; phần chặn thuộc 4b |
| INV-014 | lời khai đọc ở điểm xuất phát, mọi phần có dấu khớp (spec 3c §5.5) |
| INV-015 | đường lưu, dấu duyệt, `init` đều qua bộ quét trước khi ghi hay commit |
| INV-016 | kết quả chấm `pass` có con trỏ giải được |
| INV-017 | `plan`, `require` không chạy lệnh dự án; `next`, `save` thấy file đổi ngoài thư mục việc thì không đạt |

Thứ tự trong `next`: kiểm máy → chấm → người → máy xác nhận (“Khi nào một stage xong”). Trạng thái, mở lại, làm lại,
trần lỗi, commit: spec 3b §5.3, §5.7, §5.8.

### 5.4 Quét secret và che dữ liệu cá nhân

- Mẫu secret: khối khoá riêng PEM/OpenSSH; mã truy cập có tiền tố rõ của AWS, GitHub, Slack, Google, Stripe; JWT; mật
  khẩu nằm trong URL; phép gán (`=` hay `:`, không tính phép so sánh) cho tên chứa `password`, `passwd`, `secret`,
  `token`, `api_key` (cả `apikey`, `api-key`) với giá trị từ 8 ký tự và entropy từ 3,0 bit mỗi ký tự, trừ chỗ giữ chỗ
  (`<…>`, `${…}`, `{tên}`, `$TÊN`, `%s`, `%(tên)s`, `***`, dấu che).
- Giá trị **không đặt trong ngoặc kép hay nháy** không phải secret khi nó chứa `(` hoặc `[`, là các tên nối bằng dấu
  chấm, hoặc chỉ gồm `_` và chữ cái thường. Giá trị trong ngoặc không được miễn
  (D-090). Khi một giá trị trần được miễn vì chứa `(` hoặc `[`, các chuỗi trong ngoặc cùng dòng đứng sau dấu phẩy
  hoặc sau `or`, `||`, `??` vẫn quét theo độ dài và entropy (D-091). Chấp nhận lọt secret viết trần đúng các dạng đó.
- Kết quả chỉ nêu file, dòng, loại; **không bao giờ** in giá trị, kể cả trong thông báo lỗi.
- Bản chữ nguồn: bỏ cả đoạn, thêm `NOTICE`. File khác: không ghi gì, báo lỗi.
- Nháp nguồn là chữ thô. Nháp mở đầu bằng dạng máy ghi (`# Source n`, `## Pn` rồi `>`) bị từ chối, vì máy sẽ trích nó
  thêm một lần (D-209); chữ người gõ bằng `aw source add` giữ nguyên.
- Che dữ liệu cá nhân: mẫu của lời khai (mặc định spec 3c §5.4) và chỗ `{{pii: …}}`; chỉ áp cho nguồn; theo `Masking`.
- Test dùng bộ ví dụ đạt và không đạt cho từng mẫu; chuỗi giả được ghép lúc chạy để repo engine không chứa chuỗi
  giống secret.

### 5.5 Chấm bằng agent

- Gói chấm: luật cần phán (từ hợp đồng, lọc theo loại việc), đường dẫn artifact cùng phiên bản, hai nguyên tắc nội dung
  không tin cậy, hình kết quả.
- Lệnh `Judge` của lời khai: gói đưa vào **stdin**, **stdout** là một đối tượng JSON (được bọc trong một khối
  ` ```json `). Giới hạn 10 phút. Chạy không qua shell, ở gốc worktree.
- `CAP-require-09` chạy một lượt riêng bằng lệnh **`Judge isolated`** (mục mới của `Agent commands`): lệnh người duyệt
  cấu hình không có công cụ nào. Gói chứa sẵn chữ các đoạn `untrusted`. Không có nguồn `untrusted` thì tự đạt.
- Mỗi câu agent chấm tìm thấy phải có `ALERT-n` phủ đoạn đó, nếu không bước kế là `fix`.
- Không khai lệnh, lệnh lỗi, quá giờ hay kết quả sai hình: bước `session`. Gói ghi ở `.aw/judge/<việc>/`; phiên khác ghi
  file kết quả rồi `aw save` nó; kết quả được ghi là khởi bằng tay.
- Lượt đã giao cho phiên khác thì `aw next` giữ bước `session`, không chạy lại lệnh, khi phiên bản artifact và gói còn
  như lúc giao. Hết chờ khi phiên nộp kết quả, khi artifact hay gói đổi, hay khi người chạy `aw continue` (D-209).
- Kết quả chỉ có phán `pass` mà không con trỏ nào giải được (INV-016), không có phán `fail`: chưa phải một phán quyết;
  máy không ghi, và lượt chấm về bước `session` như trên (D-197; trước đó máy ghi kết quả đó rồi không lượt chấm nào
  khác được mở). Có phán `fail` thì kết quả vẫn là phán quyết thật: ghi lại, phán `pass` gãy thành lỗi phải sửa.
- Kết quả: `format`, phiên bản các artifact, mỗi capability `pass`/`fail`, con trỏ, ghi chú; câu nhắm vào agent. Máy
  kiểm rồi lưu vào `judgements/`; chỉ tính khi phiên bản còn hiện hành.
- `fail` cho bước `fix`, tính vào bộ đếm lỗi.

### 5.6 Lệnh của người

- `console` đòi stdin và stdout là terminal; không thì từ chối. Không biến môi trường, cờ hay file cấu hình nào bỏ qua
  được.
- Trước khi ghi dấu, lệnh in thứ sắp duyệt (gói của spec 3b §5.5) và đòi người gõ `yes`.
- Tên, email lấy từ git; thiếu thì từ chối.
- Test: thay đối tượng `console` bên trong tiến trình test; thêm test với terminal giả ở Linux, macOS cho đường thật.
  Windows: thử tay một lần trước khi đóng lát, ghi kết quả vào plan.

### 5.7 `aw init`

- Tạo nhánh `aw/setup`; sinh `aw/repo.md` đủ mục; thêm `.aw/` vào `.git/info/exclude`; in việc người cần làm tiếp.
- Dò ở lát này: dự án Python (`pyproject.toml`, `setup.py`, `requirements*.txt`) → mã production, lệnh `test` với
  báo cáo JUnit nếu thấy pytest; file hàng rào thường gặp (`.github/workflows/**`, cấu hình test, lint). Không chắc thì
  `TODO`.
- `Engine`: phiên bản và mã băm của `.pyz` đang chạy (`aw init` điền sẵn); chạy từ mã nguồn thì `TODO`. Engine từ chối
  chạy khi phiên bản khai khác phiên bản của nó, và khi chạy từ `.pyz` thì cả khi mã băm khác (SP4d4 §5); wrapper kiểm
  mã băm lúc tải (4d). Ngoại lệ sau merge ở SP4d4 §5 và SP3c §5.5: việc đã nằm trên nhánh đích thì `deploy` và
  `operate` vẫn chạy. Người chạy `python3 aw/aw.py <lệnh>`.
- Đã có `aw/repo.md` thì không ghi đè.
- `Signature: Required: yes` → mọi lệnh cần lời khai từ chối, nói rõ chưa làm.

### 5.8 Đóng gói và CI

- Một script build trong repo: kiểm `interface/`, biên dịch hợp đồng, đóng `aw`, bộ đọc, trình biên dịch cần dùng và hợp
  đồng thành `dist/aw.pyz`. **Cùng commit cho ra cùng từng byte** (thứ tự và thời gian trong file nén cố định), để mã
  băm ở E6 kiểm được.
- CI: Linux, macOS, Windows × Python 3.9 và bản mới nhất: test, `mypy`, `aw_compiler check`, build, chạy kịch bản đầu
  cuối bằng `.pyz`. Một bước so hai lần build ra cùng mã băm.

### 5.9 Kiểm thử đầu cuối

Repo mẫu nhỏ bằng Python tạo trong thư mục tạm; “agent” là script ghi nháp có sẵn; lệnh chấm là script giả. Kịch bản:
đường thẳng một việc `feature`; secret trong nguồn; câu `blocking`; câu trả lời khác giả định làm mở lại `require`; sửa
sau khi duyệt; chấm không đạt ba lần ra `stuck`; lời khai chưa duyệt; việc `high` với câu lạm dụng; `bugfix` có ghi chép
lỗi lọt; câu nhắm vào agent; mở lại `plan` và thêm nguồn; phiên mới tiếp tục chỉ từ file.

## 6. Để người làm quyết
Cấu trúc module bên trong từng thành phần; tên mã lỗi và câu chữ; trường JSON phụ; cú pháp tham số lệnh; cách phát hiện
nhánh đích và điểm fetch; bản ghim runner của CI.

## 7. Quyết định của agent (người đọc lại khi duyệt)
1. Thêm lệnh `Judge isolated` vào lời khai: một lệnh `Judge` không thể vừa có công cụ đọc file vừa không có công cụ cho
   `CAP-require-09`. **Sửa spec 3c §5.2.**
2. Thêm lệnh `aw source add`: spec 3a đòi lời người duyệt do người gõ vào `aw` mà 3b chưa có lệnh. **Sửa spec 3b §5.1.**
3. Giao thức chấm qua stdin, stdout; giới hạn 10 phút (§5.5).
4. Ngưỡng và danh sách mẫu secret (§5.4).
5. Gõ `yes` trước mỗi dấu (§5.6).
6. Build tái lập được từng byte (§5.8).
7. Lát này engine chỉ so phiên bản, wrapper so mã băm (§5.7).
8. `aw init` chỉ dò Python (§5.7).

## 8. Xong SP4a khi
- Người duyệt spec và plan.
- Điều ở §1 và mọi kịch bản §5.9 đạt trên CI ba hệ điều hành.
- Sổ đăng ký §5.3 đủ mọi mã; không luật nào của `plan`, `require` còn là “chưa làm”.
- Chỗ spec SP3 sai khi hiện thực được ghi thành quyết định và sửa spec.
