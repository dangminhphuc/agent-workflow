# SP4b2 — Engine: `implement`

Trạng thái: **đã duyệt** (D-104). Quyết định nền: D-086, D-097, D-103 (`docs/decisions.md`). Luật của quy trình: `interface/`
(`stages/04-implement.md`, `invariants.md`, `job-types.md`). Dữ liệu: `docs/specs/SP3a-data.md`. Vòng chạy:
`docs/specs/SP3b-run.md` §5.8–5.11. Repo đích: `docs/specs/SP3c-repo.md`. Khung đã có: SP4a, SP4b1.

## 1. Mục tiêu và vì sao

SP4b1 dừng khi kế hoạch task đã đủ điều kiện làm. Lát này cho agent viết mã theo kế hoạch đó, nhưng mọi lời “xong”,
“test đạt”, “không có secret” đều do máy chạy và ghi. Đây là stage đầu tiên engine chạy lệnh của dự án và đụng mã thật,
nên cũng là lần đầu thử `aw run`, quyền ghi theo task, so với điểm xuất phát và ngoại lệ.

**Xong lát này** nghĩa là: trên repo mẫu, ở Linux, macOS, Windows, bản `.pyz` đi tiếp từ `breakdown` xong → mọi task
xong, test và quét đạt → `next` nói `verify` chưa làm, thuộc SP4c. Và việc thật của SP4b1 trên repo engine đi hết
`implement` (§5.11).

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- Mọi capability của `implement` và mọi invariant kiểm ở `implement` có checker, trừ phần đã giao lát khác (bảng §5.10).
- Agent không cần biết thứ tự lệnh: `next` nêu task nào, lệnh nào, file nào cần khai.
- Repo cũ có test hỏng, secret cũ vẫn đi được: chỉ cái thay đổi làm ra mới chặn.

Không mục tiêu: sast, sca, IaC, container, kiểm danh tiếng phụ thuộc (4d, D-097, D-103); `INV-011` và lệnh
`performance` (4c); `aw import` (4c); phần chặn của `INV-018` ở `verify` (4c); “agent khác” ghi kiểm tay; hệ sinh thái
khác Python cho phụ thuộc mới; hook chặn lệnh chạy thẳng (SP5).

Phản mục tiêu: như SP4a §2; thêm —
- Một kết quả do agent tự báo (test, quét, task xong) được máy tính là bằng chứng.
- Ngoại lệ hay xác nhận phủ cả một nhóm mục.
- Giá trị secret xuất hiện trong bất cứ thứ gì engine ghi hay in.

## 3. Ràng buộc
Như SP4a §3. Lệnh dự án chạy không qua shell, ở gốc cây đang xét (SP3c §5.3). Bằng chứng gắn phiên bản thay đổi.

## 4. Phương án

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| cắt lát | một lát (D-103.2) | 4b2a/4b2b: nửa đầu không đưa được việc nào qua hết stage |
| chạy trên điểm xuất phát | worktree tạm ở commit xuất phát, dùng lại kết quả (D-103.5) | chạy trong cây việc rồi đổi commit: đụng cây agent đang sửa; không chạy: không phân biệt lỗi cũ với lỗi mới |
| commit mã | `task done` commit cả cây (D-103.6) | agent tự commit: máy không biết file đổi lúc task nào mở |
| kiểm tay | chỉ người, ở terminal (D-103.4) | agent khác qua lệnh: máy không phân biệt được agent nào |
| ngoại lệ | `exception add` + `confirm EXC-n` từng mục (D-103.8) | ngoại lệ theo nhóm: interface cấm |
| sửa sau task cuối | mở lại một task đã xong (§5.3) | lệnh commit riêng không task: mọi file đều thành “ngoài kế hoạch”, lời khai loãng |

## 5. Thiết kế

### 5.1 Phiên bản thay đổi

- **Phiên bản thay đổi** = băm của cây git ở một commit, bỏ `docs/aw/`. Lưu artifact hay dấu không đổi phiên bản; chỉ
  mã đổi mới đổi.
- Bằng chứng (`test.json`, `task.json`, `security.json`, `reproduction.json`) ghi phiên bản thay đổi và commit nó chạy
  trên. Phiên bản hiện tại khác thì lượt đó không còn là “trên phiên bản hiện tại”.

### 5.2 Lệnh

| Ai | Lệnh | Làm gì |
|---|---|---|
| agent | `task start` | mở task kế theo thứ tự, hoặc `task start TSK-n` mở lại một task đã xong (§5.3) |
| agent | `task done` | commit mọi thay đổi ngoài `docs/aw/`, đối chiếu file với `Code`, chạy `Proof`, ghi `task.json` |
| agent | `run -- <lệnh>` | chạy một dòng `Commands` của `implement` (khớp ` *`), ghi `commands.json`; ngoài danh sách thì từ chối |
| agent | `repro test:<file>::<tên>` | việc `bugfix`: khai test tái hiện; máy chạy nó trên điểm xuất phát (§5.7) |
| agent | `exception add <mục> <lý do>` | đề nghị ngoại lệ cho một mục chặn; ghi `EXC-n` vào `security.json` |
| agent | `save change.md` | lời khai của thay đổi (khuôn SP3a §5.4) |
| người | `task record TSK-n` | bản ghi kiểm tay: hỏi kiểm gì, thấy gì, vì sao không viết test được (nhiều dòng) |
| người | `confirm EXC-n` / `reject EXC-n` | từng ngoại lệ, sau khi in mục, lý do, đoạn mã (secret: chỉ vị trí) |
| người | `confirm dep:<tên>` / `reject dep:<tên>` | phụ thuộc trực tiếp mới không có `DEC` |
| người | `approve touched` | duyệt riêng phần lời khai và file hàng rào bị thay đổi đụng (`INV-018`), từng phần một |

Lệnh của người đòi terminal thật (F5). `show` nêu lệnh cho từng thứ đang chờ.

### 5.3 Vòng chạy

`next` ở `implement` tính bước theo thứ tự:

| Tình trạng | Bước |
|---|---|
| chưa có lượt trên điểm xuất phát dùng được | máy chạy test, quét, luật repo trên điểm xuất phát (§5.4), rồi tính tiếp |
| có task mở mà lần `task done` gần nhất không đạt (`Proof` hỏng, thiếu khai) | `fix` (bộ đếm trần lỗi theo task) |
| có task mở | `work`: làm task đó; gói nêu `Code`, `Proof`, file đang sửa dở ngoài `Code` |
| cây làm việc có mã đổi mà không task nào mở | `fix`: khai ở `Outside plan` hoặc mở task |
| task `manual` chờ bản ghi | `human`: `task record TSK-n` |
| còn task chưa xong | `work`: `task start` |
| mọi task xong, chưa có lượt cuối trên phiên bản hiện tại | máy chạy test, quét, luật repo, tái hiện trên thay đổi |
| checker `pre` không đạt (§5.10) | `fix`; gói nêu mục chặn, file cần khai, lối ngoại lệ |
| `EXC-n`, `dep:` chờ người | `human` |
| phần bị đụng chưa duyệt (`INV-018`) | cảnh báo ở mọi bước, không chặn ở stage này |
| còn lại | stage xong; `next` nói `verify` thuộc SP4c |

- `task done`:
  1. Cây làm việc sạch thì không commit (task chỉ chạy `Proof`).
  2. File đổi ngoài `Code` của task mở (so với commit trước) phải có dòng `Outside plan` với task đó; thiếu thì không
     commit, bước `fix` nêu đúng các file.
  3. Commit (chỉ file ngoài `docs/aw/`; file trong `docs/aw/` sửa tay thì từ chối như SP4a), chạy `Proof` trên commit đó.
  4. Đạt thì task `done` kèm phiên bản thay đổi; không đạt thì task vẫn mở, bộ đếm tăng.
- `Proof` đạt (D-103.7): mã thoát 0; dòng khớp có `Kind: test` thì báo cáo JUnit phải có và không test nào `failure`
  hay `error`. `Proof` không khớp dòng nào của `implement` (lời khai đổi giữa chừng) thì `task done` commit mã, từ chối
  chạy, và `aw next` đưa agent về `breakdown` để sửa dòng đó, không cần người (D-243).
- `Proof: manual`: `task done` commit rồi chờ `task record`. Bản ghi gắn phiên bản thay đổi lúc ghi; thiếu ý nào thì
  lệnh không ghi.
- File đổi khi không task nào mở: `next` báo, bước `fix`: khai ở `Outside plan` (cột task ghi `none`) hoặc mở task.
- **Sửa sau task cuối** (agent tự đặt): `task start TSK-n` mở lại một task đã xong; sửa trong `Code` của nó, `task done`
  chạy lại `Proof`. Task khác giữ `done` vì `Proof` của chúng đã đạt trên phiên bản lúc đó (CAP-implement-01). Cần task
  mới thì mở lại `breakdown`.
- Kế hoạch được duyệt lại (sau mở lại `breakdown`, `design`, `require`): task có khúc `TSK` đổi, hay `Serves`/`Based on`
  trỏ tới khúc đã đổi, về `todo`; task mới nối cuối là `todo` (SP4b1 §5.6). Lượt cuối hết hiệu lực.

### 5.4 Test và lượt trên điểm xuất phát

- Lượt chạy = mọi dòng `Kind: test` của `implement`, ở gốc cây đang xét; máy xoá `Report` cũ trước khi chạy. Kết quả
  từng test (`<classname>::<name>`, `passed|failure|error|skipped`) vào `test.json`. Đầu ra chỉ giữ phần trích đã quét
  secret.
- Điểm xuất phát: `git worktree add --detach` vào thư mục tạm ngoài repo, chạy, xoá. Điểm xuất phát “chưa có mã” thì
  ghi vậy, không chạy.
- Dùng lại lượt trên điểm xuất phát khi trùng — khóa gồm: commit xuất phát, digest lời khai đang đọc, digest bản lời
  khai ở đầu nhánh việc, phiên bản engine (D-103.5, D-184). Lượt chạy trong cây base dùng lệnh `test` của bản lời
  khai ở đầu nhánh việc (D-184).
- `CAP-implement-02`: test đạt ở điểm xuất phát mà trên thay đổi là `failure`/`error`/vắng không có khai ở
  `Modified tests` thì không đạt; test hỏng ở điểm xuất phát được phép vẫn hỏng. Lệnh hỏng (không báo cáo) thì không đạt.
- Lượt agent tự chạy qua `aw run` được ghi ở `commands.json`, không bao giờ vào `test.json`.

### 5.5 Quét và luật repo

Cùng một khung cho nhóm `secret` và cho `Repository rules`; nhóm khác của interface chưa làm.

- **Nhóm phải chạy:** `secret`; `sast`, `sca` luôn áp dụng; `iac`, `container` áp dụng khi cây có loại mã đó (agent tự
  đặt cách nhận: `Dockerfile*`, `*.tf`, `docker-compose*.y*ml`, `*.bicep`, file YAML có `apiVersion:` và `kind:`). Nhóm
  áp dụng, không bị lời khai tắt mà chưa làm → mục chặn “chưa làm, thuộc SP4d” (E4). Kiểm danh tiếng cũng vậy khi bật.
  Nhóm khai thêm trong lời khai (lệnh, SARIF): **chưa làm** ở lát này, chặn như trên.
- **Secret:** bộ quét của engine chạy trên mọi file được git theo dõi (trừ `docs/aw/`) ở hai cây. Phát hiện = file,
  dòng, loại, băm của dòng (không ghi giá trị). Khớp giữa hai cây: cùng file, loại, băm dòng. Không khớp = mới.
  - Chặn: mọi secret mới; secret có sẵn trong file thay đổi đụng tới.
  - Tắt tại chỗ ở điểm xuất phát chỉ gỡ được khi dòng giống hệt điểm xuất phát; chỗ tắt mới không bao giờ gỡ secret.
- **Luật repo:** chạy lệnh mỗi luật ở hai cây; dòng `<file>:<dòng>: <thông điệp>`; khớp theo file, tên luật, thông
  điệp, băm dòng. Mới và không bị tắt → chặn; mã thoát khác 0/1 → luật không chạy được → chặn.
- **Tắt tại chỗ:** mẫu của lời khai (đọc ở điểm xuất phát, `INV-014`) trên cùng dòng hay dòng ngay trên phát hiện.
- `security.json` ghi mọi nhóm (chạy, tắt kèm lời khai, không áp dụng, chưa làm, hỏng), phiên bản bộ quét (= phiên bản
  engine), phát hiện, luật, đề nghị ngoại lệ.

### 5.6 Ngoại lệ

- Mục chặn có mã ổn định trong `security.json` (`secret:<file>#L<n>:<loại>`, `rule:<tên>:<file>#L<n>`,
  `group:<nhóm>`). `exception add` chỉ nhận mục đang chặn; ghi `EXC-n` với lý do không rỗng (qua quét secret).
- Dấu `confirm EXC-n` phủ: tên việc, mục, lý do, băm của dòng mã tại chỗ (nhóm: tên nhóm và lý do chưa chạy). Dòng đổi
  (kể cả secret bị thay tại chỗ) thì dấu mất hiệu lực (CAP-implement-14).
- Ngoại lệ không áp cho quét `INV-015`. `reject` thì bước `fix` cho agent: sửa, hay viết lại lý do (mã `EXC` mới).

### 5.7 Luật theo loại việc

- **`INV-008` `bugfix`:** `repro test:<file>::<tên>`. File phải là file mới của thay đổi (agent tự đặt: mới hoàn toàn,
  để “chỉ thêm chính test đó” đúng nghĩa). Máy dựng worktree tạm ở điểm xuất phát, chép đúng file đó vào, chạy các
  dòng `test`; test phải có trong báo cáo với `failure` (không tính `error`, vắng). Trên thay đổi, lượt cuối có test đó
  `passed`. Ghi `reproduction.json`. Điểm xuất phát ở đây là điểm xuất phát hiện thời của việc: bản ghi ghi commit nó chạy; điểm xuất phát đổi (sau `aw sync`) thì INV-008 đòi chạy lại `aw repro` ở điểm xuất phát mới (D-203).
- **`INV-009` `refactor`, `perf`:** mỗi `REQ` giữ hành vi có dòng `## Tests` trỏ tới test có trong báo cáo ở điểm xuất
  phát. Phần cảnh báo ở `require` đã có.
- **`INV-010` `refactor`, `perf`:** test của báo cáo ở điểm xuất phát vắng trên thay đổi là bị xoá, trừ khi
  `Modified tests` khai `renamed <tên mới>` và tên mới có trên thay đổi.
- **`INV-012` `chore`:** không file đổi nào khớp `Production code`; mỗi thư viện đổi phiên bản (file khai Python) có dòng
  `Library versions` đúng cũ, mới.
- **`INV-006`:** mỗi `REQ` có dòng `## Tests` trỏ tới test `passed` ở lượt cuối, hoặc một task `manual` phục vụ nó có
  bản ghi. Chặt hơn SP3a §5.6: `test:` phải là test thật trong báo cáo, không chỉ là chuỗi trong file.

### 5.8 Lời khai của thay đổi (`change.md`)

| Phần | Máy kiểm |
|---|---|
| `Outside plan` | mỗi file đổi ngoài `Code` của task mở lúc nó đổi có dòng; lý do không rỗng (CAP-03) |
| `Modified tests` | mỗi file ở điểm xuất phát chứa tên của test có trong báo cáo ở điểm xuất phát mà thay đổi sửa, và mỗi test bị xoá hay đổi tên, có dòng (CAP-04) |
| `Suppressions` | mỗi dòng thêm (diff) khớp mẫu tắt tại chỗ có dòng `code:` và lý do (CAP-07) |
| `New dependencies` | mỗi tên mới ở `[project] dependencies`, `[project.optional-dependencies]` của `pyproject.toml`, hay `requirements*.txt` có dòng; `DEC-n` phải có phương án được chọn nêu tên nó trong `Dependencies`, không thì lý do (CAP-09) |
| `Library versions` | `INV-012` |
| `Knowledge` | mỗi `REQ`/`DEC` có `Durable: yes` có `doc:` trỏ tới file thay đổi thêm hay sửa, đúng khuôn SP3c §5.7 (CAP-12) |
| `Tests` | `INV-006`, `009` |

- “Mỗi file sửa test” ở mức file (agent tự đặt): khai `<file>` một dòng là đủ cho mọi test trong file đó; xoá hay đổi
  tên thì khai từng test. Cái giá: thô, nhưng không cần hiểu ngôn ngữ của test.
- `dep:<tên>` cần người (CAP-10, 11): dấu phủ tên, phiên bản ghi ở file khai, lý do.
- `change.md` không có dấu duyệt cả khối (Approval `no`); `built_from` như mọi artifact.

### 5.9 Quyền

- `aw run` và `Proof` chỉ chạy dòng `implement` của lời khai đọc ở điểm xuất phát; mọi lần chạy vào `commands.json`.
- Đổi mã ở stage trước `implement` vẫn không đạt như SP4a. Ở `implement`, quyền ghi được giữ bằng `Outside plan`.
- Mạng: không giữ ở lát này (giới hạn đã nhận ở SP3b §5.9).

### 5.10 Kiểm

| Luật | Cách giữ |
|---|---|
| CAP-implement-01 | `task.json`: thứ tự, `Proof` đạt hay bản ghi tay đủ ý |
| CAP-implement-02 | §5.4 |
| CAP-implement-03, 04, 07, 09, 12 | §5.8 |
| CAP-implement-05, 06 | §5.5; nhóm chưa làm chặn |
| CAP-implement-08 | “chưa làm, SP4d”, chặn trừ khi lời khai tắt |
| CAP-implement-10, 11 | dấu `dep:` |
| CAP-implement-13, 14 | §5.6 |
| INV-006, 008, 009, 010, 012 | §5.7 |
| INV-011 | “chưa làm, SP4c” (việc `perf` chặn) |
| INV-018 | cảnh báo; phần chặn SP4c |
| INV-001, 005, 014, 015, 016, 017 | mở sang `implement` |

Sổ đăng ký: dòng “chưa làm” của `verify` vẫn là SP4c; `EXC` trong `pointers` giải được.

### 5.11 Kiểm thử

Unit test cho từng checker, bộ đọc JUnit, khớp phát hiện, đọc file khai Python. Repo mẫu có một bộ test Python nhỏ
chạy bằng lệnh khai (không cần `pytest`: bộ chạy thử viết bằng thư viện chuẩn, xuất JUnit). Kịch bản đầu cuối thêm:
`feature` hai task đường thẳng; `Proof` hỏng ba lần → `stuck`; file ngoài `Code` phải khai; task `manual`; test có sẵn
hỏng ở điểm xuất phát vẫn hỏng; secret mới chặn rồi sửa; secret có sẵn ở file bị đụng → ngoại lệ được xác nhận → dòng
đổi → mất dấu; luật repo mới vi phạm; phụ thuộc mới có `DEC` và không có `DEC`; `bugfix` tái hiện đạt và tái hiện
`error`; `refactor` xoá test; `chore` đụng mã production; mở lại task sau task cuối; mở lại `breakdown` đưa task về
`todo`; nhóm `sast` không tắt → chặn.

Repo thật (D-103.13): việc của SP4b1 trên repo engine đi tiếp tới hết `implement`, `Commands` có
`pytest --junitxml=<report>`; người làm các bước của người, agent không gõ hộ.

## 6. Để người làm quyết
Cấu trúc module; tên mã lỗi và câu chữ; trường JSON phụ; thư mục tạm của worktree; giới hạn thời gian lệnh (nếu có).

## 7. Quyết định của agent (người đọc lại khi duyệt)
1. Phiên bản thay đổi là cây git bỏ `docs/aw/` (§5.1).
2. Sửa sau task cuối bằng mở lại một task đã xong (§5.3). **Sửa spec 3b §5.1** (`task start TSK-n`).
3. Thêm lệnh `repro`, `exception add`, `task record`, `approve touched` (§5.2). **Sửa spec 3b §5.1.**
4. Test tái hiện phải ở file mới; chỉ `failure` tính là đỏ (§5.7). Cái giá: test cần sửa mã trợ giúp không tái hiện được.
5. Khai sửa test ở mức file (§5.8).
6. Cách nhận IaC, container theo tên file (§5.5); nhóm khai thêm chưa làm, chặn.
7. Tắt tại chỗ: cùng dòng hay dòng ngay trên (§5.5).
8. `test:` ở `## Tests` phải là test có trong báo cáo (§5.7). **Sửa spec 3a §5.6** (giới hạn đã được nới chặt).

## 8. Xong SP4b2 khi
- Người duyệt spec; plan duyệt sau lần thử repo thật của SP4b1 (D-103.1).
- Điều ở §1 và kịch bản §5.11 đạt trên CI ba hệ điều hành; không luật nào của `implement` còn “chưa làm” ngoài bảng §5.10.
- Chặng repo thật đã chạy, kết quả ghi vào plan.
- Chỗ spec SP3 sai khi hiện thực được ghi thành quyết định và sửa spec.
