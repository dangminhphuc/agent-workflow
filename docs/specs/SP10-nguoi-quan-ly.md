# SP10 — Người quản lý: 4 lệnh, luật, và gói một mã

Trạng thái: **đã duyệt** (D-213, 2026-12-24). Quyết định nền: D-211, D-212; giữ D-004, D-122, D-123. Bằng chứng: bản ghi demo
`docs/trial/demo/2026-12-24-W1-kiem-tra-sdt.md`. Năm câu người đã chọn nằm ở §7.

## 1. Mục tiêu và vì sao

Người đang làm việc của người ký giấy: khoảng 31 lượt quyết mỗi việc, phần lớn là “bỏ qua” phát hiện nhỏ, mà phải rời phiên agent sang terminal để
gõ. SP10 đưa người về vai quản lý: **định hướng trước, xử lý ngoại lệ ở giữa, chịu trách nhiệm ở cuối.**

Xong SP10 thì người:
- làm mọi việc của mình bằng bốn lệnh, trong phiên agent;
- đổi ý bất cứ lúc nào trước khi merge, và biết ngay phần nào phải làm lại;
- đặt luật một lần, agent tự quyết việc nhỏ theo luật và báo lại;
- không bao giờ phải hỏi “đã ghi file chưa”, “mã này là gì”, “tự kiểm thế nào”.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Không mục tiêu:
- Nhiều người duyệt theo vai. Engine vẫn coi mỗi việc có một người duyệt.
- Đường ngắn cho việc sửa gấp.
- Giới hạn thời gian hay chi phí: engine không đo được hai thứ đó. Chỉ có `Failure limit` như hiện nay.
- Chữ ký chống giả dấu (vẫn hoãn, D-131). Adapter cho agent khác Claude Code.

Phản mục tiêu:
- Agent ghi được dấu duyệt của người, hay dấu do agent quyết mang tên người.
- Một luật mở được merge, phát hành, hay một chặn an toàn.
- Agent kể lại gói bằng lời của nó, và người duyệt theo lời kể đó.
- Người phải nhớ tên stage, tên artifact, hay một lệnh thứ năm.
- Bỏ Claude Code đi thì engine không dùng được nữa (D-004).

## 3. Ràng buộc

Đã thử (Claude Code, `claude -p`, 2026-12-24):
- hook `UserPromptExpansion` nhận **nguyên văn** lệnh người gõ, kể cả tiếng Việt có dấu, chặn được trước khi tới agent, và lý do chặn hiện ra cho người;
- agent gọi lệnh qua tool `Skill` thì hook này **không** chạy; thêm `disable-model-invocation: true` thì lời gọi bị từ chối;
- agent chạy `claude -p "/aw-approve …"` trong `Bash` thì hook **có** chạy: đây là đường giả dấu. Biến môi trường không giúp phân biệt được.

Theo tài liệu hook, chưa thử:
- chữ trong `systemMessage` hiện cho người, tối đa 10.000 ký tự; tài liệu **không nói** sự kiện `Stop` có hiện nó không;
- `cwd` đi theo agent vào worktree, còn `CLAUDE_PROJECT_DIR` giữ thư mục mở phiên.

Còn lại như SP5a §3. Lệnh của người có thể tới đúng lúc agent đang `aw save`, nên hai bên không được ghi đè `state.json` của nhau.

## 4. Phương án

Sáu giải pháp tổng thể và lý do loại: D-211. Các chỗ còn lại:

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| Ai nhận lệnh của người | hook gọi engine, engine tự ghi dấu, agent không chen vào | agent đọc lệnh rồi gọi `aw`: agent tự ghi được dấu |
| Ai hiện gói | agent in, engine đối chiếu nguyên văn lúc agent dừng, sai thì bắt in lại (D-214) | agent in, không ai kiểm: chữ có thể khác nội dung được duyệt. Engine in thẳng: Claude Code chèn tiền tố vào từng dòng (`SP10-poc.md`) |
| Luật viết thế nào | người nói tự nhiên; agent dịch thành một dòng có khuôn; người duyệt bản dịch | người viết đúng cú pháp: khó nhớ. Agent tự hiểu, không cần xác nhận: sai mà không ai biết |
| Agent được quyết gì | danh sách đóng trong engine (§5.5) | luật mở được mọi trường của người: một câu mơ hồ mở cả chặn an toàn |

## 5. Thiết kế

### 5.1 Bốn lệnh

| Lệnh | Việc |
|---|---|
| `/aw` | xem đang ở đâu, cái gì chờ mình; đang tới lượt agent thì agent làm tiếp |
| `/aw <lời>` | giao việc, đổi ý, hỏi, dừng, làm tiếp, huỷ |
| `/aw <mã> <lời>` | quyết hay đổi đúng một mục: `Q-1`, `REQ-2`, `DEC-1`, `FIND-3`… |
| `/aw-approve [mã]` | duyệt gói đang chờ |
| `/aw-reject <lý do>` | từ chối gói đang chờ; không có gói nào chờ thì phải nêu tên: `/aw-reject design: <lý do>` (D-225) |
| `/aw-rule [luật]` | đặt, thu hồi luật; để trống thì liệt kê |

Bốn lệnh này gánh hết các lệnh “(chỉ người)” hiện có:

| Hiện nay | Thành |
|---|---|
| `approve` (mọi đích), `confirm`, `read-sensitive`, `declaration check --run` | `/aw-approve` |
| `reject`; `reopen` khi người gọi | `/aw-reject`, hoặc `/aw <mã> <lời>` |
| `answer`, `choose`, `set`, `task record` | `/aw <mã> <lời>` |
| `accept` | nằm trong gói báo cáo rà; người yêu cầu là người khác thì `/aw <tên> chấp nhận: <lời>` |
| `source add`, `import`, `comment` | `/aw <lời, hay đường dẫn file>` |
| `continue` | `/aw tiếp` |

Các lệnh terminal cũ vẫn chạy: đó là đường cho agent khác Claude Code, và đường dự phòng khi hook hỏng. Một test canh rằng mọi lệnh “(chỉ người)” đều có
đường qua bốn lệnh.

### 5.2 Đường đi của một lệnh

1. Người gõ. Hook `UserPromptExpansion` chuyển nguyên văn cho lệnh mới `aw person --format claude`.
2. Engine quét secret (`INV-015`), kiểm mã, rồi ghi ngay trong hook. Tới đây agent chưa được gọi.
3. **Ghi được:** engine hiện kết quả cho người và cho lệnh đi tiếp tới agent. File lệnh chỉ bảo agent chạy `aw next`, nên agent làm tiếp luôn, người
   không phải gõ thêm gì.
4. **Không ghi được** (mã sai, mã cũ, lời có secret): hook chặn lệnh, người thấy lý do, agent không được gọi.
5. `/aw <lời>`: engine ghi lời đó vào việc trước, rồi agent mới xử lý (§5.4).

Mỗi dấu ghi thêm: gõ qua phiên agent, mã gói, nguyên văn lệnh. Tên người lấy từ git như hiện nay.

**Chống agent tự duyệt.** Trong worktree của việc có bốn đường để thử giả dấu. `aw guard` hiện đã chặn ba: tool `Skill`, `claude -p`, sửa file dấu. Đường
thứ tư, `aw person`, đang lọt vì hook cho qua mọi lệnh bắt đầu bằng `aw` (đã kiểm trên `dev11`): SP10a phải thêm luật chặn. **Giới hạn phải nói rõ:** ngoài worktree, hoặc từ mã test mà agent viết, một agent cố tình vẫn giả được. Mức này ngang với giả terminal hiện nay (D-149), không
kém hơn, cũng không hơn. Chỉ chữ ký mới chặn được.

### 5.3 Gói và mã

Mỗi lần dừng, engine gom **mọi thứ đang chờ** thành một gói với một mã. Mã là 4 ký tự đầu của SHA-256 tính từ danh sách mục và nội dung từng mục.
Duyệt gói thì engine ghi một dấu riêng cho từng mục, nên các luật “duyệt từng quyết định” vẫn đúng.

Màn hình mẫu: W-1 ở `require`, sau khi sửa cả bốn điểm, với tên file và mã của engine thật:

```text
aw · 2026-12-24-kiem-tra-sdt               stage: require (2/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phạm vi       đổi 1 dòng
  yêu cầu       REQ-1 … REQ-7   (REQ-2, REQ-6 vừa đổi)
  giả định      Q-1 … Q-4       (chưa cần bạn trả lời)
  rủi ro        normal

ĐỌC Ở ĐÂU       docs/aw/2026-12-24-kiem-tra-sdt/
  requirements.md, open-questions.md, work-item.md
  đã lưu và commit ở nhánh việc; chưa có dòng mã nào
TỰ KIỂM
  xem phần vừa đổi:  ! git show HEAD

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw REQ-2 <điều muốn đổi>     đổi một mục
  /aw-reject <lý do>            chưa đúng, làm lại

Mã D25F là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.
```

Luật của màn hình:

1. **Một mã cho cả gói**, ghi ngay dòng đầu. Dòng `/aw <mã> …` luôn dùng một mục có thật trong gói.
2. **Giải thích mã** (hai dòng cuối) chỉ ở gói đầu tiên của mỗi việc, tức khi việc chưa có dấu nào của người. Các gói sau chỉ in mã.
3. **`/aw-approve` không kèm mã** chỉ có hiệu lực khi đủ bốn điều: đúng một gói đang chờ; engine đã hiện gói đó trong chính phiên này; nội dung chưa đổi từ
   lúc hiện; gói không phải merge. Thiếu một điều thì chưa ghi gì, engine hiện lại gói và nói vì sao.
4. **File và cách tự kiểm** có ở mọi lần dừng. Cách tự kiểm theo stage: `require`, `design` so với bản trước; `verify` có lệnh chạy lại test,
   cách mở sản phẩm, và bảng “nhập gì, phải thấy gì” lấy từ các yêu cầu.

5. **Không cắt thứ người đang duyệt** (D-218). Cảnh báo, việc bỏ stage kèm lý do, câu hỏi còn mở kèm giả định, lý do của ngoại lệ và
   phụ thuộc mới được in trọn; quyết định thiết kế cũng vậy, kèm tên phương án không chọn, và phạm vi ghi điểm xuất phát (D-221). Gói dài quá thì chỉ cắt danh sách, và nói còn mấy dòng ở file nào. Mã tính cả mọi dòng đã hiện.
6. **Bước chỉ `aw next` thấy được** (phát hành đang chờ hay đã hỏng, lượt rà không chạy được…) vẫn hiện ở `/aw`: engine giữ bước đó
   khi các file của việc chưa đổi. Từ bước đã giữ không duyệt được gì.

**Gói hiện ra thế nào** (sửa theo D-214). Agent in gói ở cuối câu trả lời. Khi agent dừng, hook `Stop` đưa câu trả lời đó cho engine, và engine so với gói thật
từng chữ. Khớp thì ghi nhận “đã hiện trong phiên này”; thiếu hay khác thì bắt agent in lại một lần; vẫn sai thì người thấy một dòng bảo gõ `/aw`. Gõ `/aw` lúc
có gói chờ thì engine tự in gói, không qua agent.

### 5.4 Chỉ đạo: `/aw <lời>`

Lời người nói luôn được giữ nguyên văn, và **đi trước mọi việc khác**: còn chỉ đạo chưa xử lý thì `aw next` không đưa bước nào khác.

**Mở đầu bằng mã** thì engine tự hiểu, không qua agent: `/aw Q-1 30 phút` là câu trả lời, `/aw DEC-1 C vì …` là chọn phương án, `/aw FIND-2 sửa` là quyết phát
hiện. Phần sau mã không khớp khuôn thì coi là lời muốn đổi mục đó.

Bốn điều chặn việc hiểu nhầm (D-218). Khuôn nói rõ (`sửa`, `bỏ: <lý do>`, `B vì <lý do>`, bản ghi kiểm có `|`) thì không đoán; các
lời còn lại:

- **Câu hỏi thì không ghi:** kết thúc bằng `?`; hoặc bắt đầu bằng “tại sao”, “vì sao”, “sao”, “giải thích”; hoặc từ hai chữ trở lên
  và kết thúc bằng “gì”, “vậy”, “nào”, “sao”, “không”, “chưa”, “đâu”, “đâu rồi”. Kết thúc bằng dấu chấm thì không bao giờ là câu hỏi.
- **Lời đồng ý trên một mục** (“ok”, “duyệt”, “đúng rồi”, “giữ nguyên”…) không đổi gì; engine nhắc gõ `/aw-approve`.
- **Trả lại phải gõ hai lần** (D-221): lời đổi một `REQ`, `DEC` hay `TSK` chỉ trả artifact lại khi người gõ lại y hệt ở lệnh kế.
  Từ `implement` trở đi, câu hỏi lại còn nói sẽ mất gì. Engine không dùng AI để đoán ý. `/aw-reject` không hỏi lại.
- **Gõ không dấu vẫn là từ lệnh** (D-221): `giu` là `giữ`, `duyet` là `duyệt`. Chữ có dấu khác thì là chữ khác.
- **Lùi lời từ chối** (D-221): file vừa bị chính người từ chối mà chưa đổi thì `/aw-approve` nhắc lại lý do, và
  `/aw-approve <mã>` duyệt đúng bản đó. Luôn cần mã.
- **Lời sau `/aw-next`** không được ghi; engine nói ra điều đó.
- **Việc đã merge** thì không mở lại; engine fetch nhánh đích trước khi trả lời, khi đã có báo cáo rà được duyệt.

**Không có mã, trước khi work item được duyệt** (làm ở SP10a, D-220): lời là nguồn của người. Engine ghi ngay trong hook, đúng từng
chữ, không qua agent xếp loại. Không ghi: câu hỏi, và lời dưới ba chữ không kết thúc bằng dấu chấm. `/aw` trơn khi việc chưa có
nguồn thì chỉ cách gõ, không gọi agent. Sau khi duyệt thì lời thành chỉ đạo `DIR-n` (SP10b, bảng dưới); câu hỏi, và lời dưới ba chữ không có dấu chấm, chỉ gửi cho agent.

**Không có mã** thì agent xếp loại, rồi engine in loại đó ra để người bắt lỗi:

| Loại | Engine làm |
|---|---|
| hỏi | không đổi gì; mã đang chờ vẫn còn hiệu lực |
| đổi ý | mở lại stage sớm nhất bị đụng, sửa đúng phần liên quan, hiện trước và sau, cấp mã mới |
| thêm nguồn | ghi thành nguồn do người đưa; phạm vi duyệt lại |
| dừng, làm tiếp | giữ nguyên mọi thứ; `aw next` báo đang tạm dừng cho tới khi người gõ `/aw tiếp` |
| huỷ việc | trình gói “huỷ việc”, luôn cần mã; người duyệt mới huỷ; nhánh và hồ sơ được giữ; gõ `/aw tiếp` hai lần thì rút lệnh huỷ |
| việc mới | chỉ báo ra, kèm dòng để mở việc ở checkout chính (tạo việc trong cùng phiên: SP10d phần B, §7 câu 5) |

Làm ở SP10b (plan `docs/plans/SP10b-chi-dao.md`), khác hay thêm so với bảng:
- `dừng`, `tiếp`, `huỷ việc` gõ thẳng thì engine tự hiểu, không qua agent.
- Còn lời chưa đọc thì không duyệt, không từ chối được gì; mọi lệnh ghi của agent (`aw save`, `aw task`, `aw sync`, `aw redo add`, `aw exception add`, `aw repro`, `aw rule use`) cũng bị từ chối, kể cả khi việc đang nghỉ hay đã huỷ.
- `/aw DIR-n <lời>` nói lại: agent đọc lại cả lời và được giữ cách hiểu cũ, vì người có thể chỉ thêm chi tiết; giữ thì engine nói cho người biết là vẫn hiểu như trước (D-256).
- Đổi ý mà không phải đổi chữ nào: agent lưu lại đúng bản đang có, engine ghi vào `Unchanged`, và người xác nhận “giữ nguyên” (D-255). Có phần người duyệt đã đổi thì không hỏi, chỉ báo một dòng.
- Huỷ, và rút lại lệnh huỷ: PR do engine mở và mã chưa đổi thì engine đẩy nhánh trong chính lệnh của người, để cổng của PR đóng hay mở theo (D-255).
- `aw say "<lời>"` là đường ở terminal.

Khi đổi ý:
- chưa có task nào xong bị ảnh hưởng thì sửa luôn rồi trình, như ở W-1;
- có task đã xong phải làm lại thì **hỏi trước**: engine liệt kê dấu duyệt sẽ mất và task phải làm lại, người duyệt rồi agent mới làm;
- agent được phản biện một lần, ngắn, rồi làm theo.

### 5.5 Luật: `/aw-rule <luật>`

Ba loại, khác nhau ở chỗ ai được làm gì:

| Loại | Ví dụ | Hiệu lực | Ai kiểm |
|---|---|---|---|
| ràng buộc | “không thêm thư viện mới”, “tên repo không chứa `-`” | tới khi thu hồi | có trong mọi gói giao cho agent; agent rà phán, trái luật là phát hiện mức chặn |
| tự quyết | “phát hiện nhỏ thì bỏ qua, ghi lý do” | tới khi thu hồi | máy, theo danh sách đóng |
| uỷ quyền | “tự duyệt yêu cầu và thiết kế của W-1” | một việc, hết khi việc xong | máy, theo danh sách đóng |

**Danh sách đóng.** *Tự quyết*: phát hiện mức nên sửa (sửa hay bỏ qua), đánh dấu lưu bền. *Uỷ quyền*: duyệt phạm vi, yêu cầu, thiết kế; chỉ khi việc rủi
ro thường và không còn câu hỏi chặn. Thêm mục vào danh sách cần một `D-NNN` mới.

**Không bao giờ giao được:** merge, phát hành, đường lui, báo cáo rà, lời chấp nhận, mức rủi ro, ngoại lệ, lời khai, file hàng rào, mã nhạy cảm, phụ thuộc mới,
sự cố ở `operate`.

Đặt luật diễn ra thế này:

```text
› /aw-rule phát hiện nhỏ thì tự bỏ qua, ghi lý do

aw · luật mới, chưa có hiệu lực
  Lời bạn   : "phát hiện nhỏ thì tự bỏ qua, ghi lý do"
  Tôi hiểu  : tự quyết · phát hiện mức nên sửa → bỏ qua, kèm lý do
  Áp cho    : mọi việc của repo này, tới khi bạn thu hồi
  Không đụng: phát hiện mức chặn; merge; phát hành
  Thử trên W-1: FIND-1, FIND-2 sẽ được bỏ qua mà không hỏi bạn

  /aw-approve                   đúng ý, cho hiệu lực
  /aw-rule <nói lại>            chưa đúng
```

- Lời không khớp loại nào thì engine nói không đặt được và vì sao, không đoán.
- `/aw-rule bỏ 1` thu hồi ngay, không hỏi lại. Quyết định đã làm theo luật đó vẫn giữ, trừ khi người đổi.
- Quyết định theo luật ghi là “agent, theo luật 1”, kèm bản luật lúc đó. Báo cáo rà có bảng liệt kê hết; người đổi từng dòng bằng `/aw FIND-3 sửa`.
- Agent thấy phải làm trái một ràng buộc thì dừng và trình. Hai luật trái nhau cũng vậy.

### 5.6 Merge

Merge là một gói riêng, luôn cần gõ mã. Gói ghi: phiên bản đã rà, nhánh đích có gì mới không, có phát hành không, đường lui. Duyệt gói là duyệt cả bốn điều đó.
Ai chạy lệnh merge: §7 câu 2.

### 5.7 `interface/` phải đổi

| Chỗ | Đổi |
|---|---|
| Trang tổng quan, Khái niệm | thêm **Luật** và **Chỉ đạo**; **Dấu duyệt**: một lần duyệt gói là duyệt từng mục gói liệt kê; quyết định theo luật không phải dấu của người |
| Trang tổng quan, “Khi nào một stage xong” | bước 2: người duyệt quyết, hoặc một luật còn hiệu lực đã quyết thay ở mục cho phép |
| `CAP-plan-03`, `CAP-require-04`, `CAP-design-04` | cho uỷ quyền theo §5.5 |
| `CAP-require-11`, `CAP-design-06`, `CAP-verify-08` | cho tự quyết theo luật |
| `CAP-deploy-02`, Khái niệm “Merge” | theo câu trả lời ở §7 câu 2 |
| Capability mới ở `verify` | thay đổi không trái ràng buộc nào của người (agent phán) |
| Invariant mới | mọi quyết định theo luật trỏ tới một luật có dấu của người, còn hiệu lực lúc quyết, nằm trong danh sách đóng, và có mặt trong báo cáo rà (máy phán) |

**Đã làm khác bảng trên và khác §5.5 (SP10c):**

- Capability mới là `CAP-verify-20`, invariant mới là `INV-019`. `CAP-implement-10` cũng đổi: phụ thuộc trỏ tới một quyết định do luật duyệt thay thì người vẫn xác nhận. Không có điều này thì uỷ quyền thiết
  kế đưa được thư viện mới vào repo.
- Uỷ quyền chặt hơn §5.5: có nguồn `untrusted`, chỗ đã che, `ALERT`, artifact người đã từ chối, hay artifact do phiên của agent tự chấm dù lời khai có lệnh chấm thì vẫn chờ người. Mức rủi ro do chính
  người chốt khi duyệt luật uỷ quyền; agent thấy cao hơn thì dừng.
- Dấu lưu bền do luật đặt được, không bỏ được; dấu người đã đặt hay đã bỏ thì luật không đụng.
- `/aw-rule <lời>` giữ nguyên văn lời; agent viết nó thành một dòng theo khuôn bằng `aw rule propose`, engine đọc lại dòng đó và trình người. Lời gõ đúng khuôn thì engine đọc luôn. `/aw-reject` bỏ đề nghị.
- “Hai luật trái nhau”: hai luật tự quyết cùng một mục mà khác kết quả thì engine không cho đặt luật thứ hai. Hai ràng buộc trái nhau thì máy không biết; agent thấy thì dừng và nói.
- Sau lượt rà cuối (D-252): nhãn tin cậy do agent ghi không mở được uỷ quyền phạm vi; yêu cầu xin bỏ bước, hay bước người đã mở lại, thì chờ người; luật chỉ quyết trên báo cáo mà agent rà đã đọc; hai luật trái nhau gộp từ
  hai máy thì không luật nào quyết; repo chưa có luật thì `aw next` không hỏi mạng thêm lần nào.

### 5.8 Thử

- Mỗi luật ở §5.3, §5.4, §5.5 có test đơn vị; riêng `/aw-approve` không mã có đủ bốn trường hợp thiếu điều kiện.
- Danh sách “không bao giờ giao được”: mỗi mục một test, luật cố mở nó thì bị từ chối.
- Giả dấu từ trong worktree: `Skill`, `claude -p`, `aw person`, sửa file. Cả bốn phải bị chặn.
- e2e trên `.pyz`: một việc đi hết 8 stage chỉ bằng JSON của hook, không gõ lệnh terminal nào.
- Chạy lại demo theo D-212 với engine thật. Không vướng cũ nào được xuất hiện lại.

## 6. Cắt lát

Mỗi lát có plan riêng, dùng được ngay khi xong.

| Lát | Có gì | Người được gì |
|---|---|---|
| SP10a | thử hook (§9); `aw person`; `/aw`, `/aw <mã> …`, `/aw-approve`, `/aw-reject`; gói một mã với bốn điểm sửa | bỏ hẳn việc sang terminal |
| SP10b | chỉ đạo: đổi ý, hỏi, dừng, huỷ; phỏng vấn trước (§7 câu 1) | định hướng được bất cứ lúc nào |
| SP10c | `/aw-rule`; sửa `interface/` | bớt lượt quyết: ước tính từ khoảng 31 còn khoảng 12 mỗi việc |
| SP10d | merge bằng mã; mở việc trong cùng phiên; bỏ ba lệnh cũ; tài liệu; demo lại | một phiên từ đầu tới cuối |

## 7. Người đã chọn (D-213: cả năm theo cột “Chọn”)

| # | Câu hỏi | Chọn | Đã loại |
|---|---|---|---|
| 1 | Agent có phỏng vấn bạn **trước khi** viết yêu cầu không? (vướng 5 của demo, chưa nằm trong bốn điểm đã chốt) | Có: tối đa 3 câu, chỉ hỏi điều người mới biết (cho ai dùng, vì sao, thế nào là đạt), hỏi một lần. Người gõ `/aw cứ viết đi` thì bỏ qua | Viết trước với giả định như W-1 |
| 2 | Ai chạy lệnh merge sau khi bạn gõ mã? | Engine chạy, ngay trong lệnh của bạn, ghi tên bạn. Agent vẫn không merge được. Nhánh đích có bảo vệ thì dùng lệnh merge khai trong lời khai | Bạn tự merge ở git hay GitHub như hiện nay |
| 3 | Luật cho mọi việc lưu ở đâu? | Nhánh `aw-records`: có hiệu lực ngay, không đụng nhánh đích, có lịch sử | File trong nhánh đích: team rà được qua PR, nhưng chỉ có hiệu lực cho việc mở sau khi merge |
| 4 | Mục nào không gom vào gói chung mà có gói riêng? | Ngoại lệ, lời khai, file hàng rào, mã nhạy cảm, merge. Chúng hiếm, và là chỗ ký nhầm thì đắt | Gom hết, trừ merge |
| 5 | `/aw <việc mới>` làm tiếp ngay trong phiên đó? | Có, nếu P3 ở §9 đạt; không thì mở phiên mới như hiện nay | Luôn mở phiên mới |

## 8. Quyết định của agent (người đọc lại khi duyệt)

1. Giữ các lệnh terminal cũ làm đường dự phòng (§5.1).
2. `/aw-reject` khi không có gói nào chờ thì rút lần duyệt gần nhất, làm ngay: đây là chiều an toàn. **D-225 thay:** phải nêu tên artifact; lần gần nhất thường không phải thứ
   người muốn trả lại.
3. Thu hồi luật có hiệu lực ngay, không cần duyệt.
4. Phụ thuộc mới không uỷ quyền được (chưa nói tới lúc người chọn giải pháp): nó đưa mã của người khác vào repo.
5. Báo cáo rà không uỷ quyền được: đó là chỗ người xem lại mọi thứ agent đã quyết theo luật.
6. Mã giữ 4 ký tự: nó chống duyệt nhầm bản, không chống giả.

## 9. Thử hook

Người đã bỏ qua phần thử tay trước plan (D-214). Phần tự động (`claude -p`) đạt, kết quả ở `SP10-poc.md`. P1–P4 được thử ở phiên thật, trong task cuối của
SP10a. SP10a đã đóng ngày 2026-12-29 (D-242); P3 chưa thử đúng câu dưới, để lại cho SP10d.

| # | Thử | Không đạt thì |
|---|---|---|
| P1 | Người gõ `/aw-approve X` ở phiên tương tác: hook nhận nguyên văn; khi chặn thì lý do hiện ra; khi cho qua thì chữ của engine vẫn hiện và agent chạy tiếp | dừng SP10, xem lại D-211 |
| P2 | Gói hiện đúng nguyên văn khi agent dừng, đọc được | gói hiện khi gõ `/aw` (§5.3) |
| P3 | Hook ở checkout chính vẫn chạy sau khi phiên vào worktree của việc (`aw guard` cũng phải tìm việc theo `cwd`; nay nó tìm theo `CLAUDE_PROJECT_DIR`) | mỗi việc mở một phiên mới |
| P4 | Người gõ lệnh lúc agent đang làm: hook chạy ngay hay chờ hết lượt | ghi rõ vào tài liệu; dừng gấp thì bấm Esc trước |
| P5 | Agent trong worktree cố tự duyệt bằng bốn đường ở §5.2 | bịt đường đó rồi mới viết tiếp |

## 10. Xong SP10 khi

- Người duyệt spec này và từng plan.
- §5.8 xanh trên CI.
- Một việc thật đi hết 8 stage, người chỉ dùng bốn lệnh, có bản ghi theo D-212. Đo số lượt quyết và so với 31.
- Không vướng nào của W-1 xuất hiện lại.
