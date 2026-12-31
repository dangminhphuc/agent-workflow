# Dùng với Claude Code

Bản này viết cho người dùng engine `aw` trong Claude Code. Adapter chỉ **chặn trước và chỉ đường**; kết quả vẫn do các
bước kiểm của engine quyết (engine vẫn chạy khi không có Claude Code).

## Vòng làm việc

Bạn chỉ gõ lệnh gạch chéo trong phiên Claude Code. Việc duy nhất ở terminal là tải engine và chạy `init` lần đầu; trong phiên
gõ dòng đó sau dấu `!` cũng được.

1. **Cài, một lần cho mỗi repo.** Tải `aw.pyz`, chạy `python3 aw.pyz init` (xem `docs/guide/cai-dat-va-loi.md`). Mở phiên Claude Code
   mới ở checkout đó và gõ `/aw-setup`. Agent điền lời khai `aw/repo.md`, thử từng lệnh, hỏi bạn chỗ phải chọn. Rồi:
   - gõ `/aw` để đọc lời khai cùng mã của nó, gõ `/aw-approve <mã>` để duyệt;
   - agent đẩy nhánh `aw/setup`, mở PR; bạn merge.
2. **Giao việc.** Mở Claude Code ở checkout chính, gõ `/aw <việc bạn muốn>`. Engine giữ đúng chữ bạn gõ; agent đặt tên việc, tạo worktree
   của nó và vào đó. Claude Code hỏi cho vào worktree thì bấm đồng ý (nó hỏi mỗi lần, dù settings đã cho phép).
3. **Làm.** Agent lặp `next` → làm → `save` ngay trong phiên đó. Tới bước chờ người, nó dừng và in **gói đang chờ bạn**. Việc xong thì gõ
   `/aw <việc kế>` ở chính phiên này. Xem thêm [Một phiên, nhiều việc](#một-phiên-nhiều-việc).
4. **Quyết** bằng ba lệnh ở mục dưới. Không nhớ đang ở đâu thì gõ `/aw`: nó nói stage, tới lượt ai, phải gõ gì. `/aw` ở checkout chính
   khi phiên chưa ở việc nào thì liệt kê mọi việc.
5. **Sau khi báo cáo rà được duyệt:** `deploy` (quyết phát hành, merge) rồi `operate` (theo dõi bản phát hành):
   `docs/guide/sau-khi-merge.md`. Lời khai có mục `## Pull request` thì duyệt gói `deploy` xong là nhánh đã lên `origin` và pull request
   đã mở; bạn merge nó rồi gõ `/aw tiếp`. Có thêm dòng `Merge` thì gõ mã của gói merge là engine merge ngay:
   [cách khai](sau-khi-merge.md#để-engine-merge-khi-bạn-gõ-mã).

Lệnh engine trong mọi thông báo viết là `python3 aw/aw.py <lệnh>`: `aw` trần trong `PATH` có thể là bản engine khác.

**Đổi dòng `- Engine:`** (ghim bản engine mới) hay đổi lời khai: sửa ở **nhánh đích**, gõ `/aw` ở checkout chính để đọc phần đổi, `/aw-approve <mã>`
để duyệt, TRƯỚC khi mở việc mới. Dấu commit trên nhánh việc không đếm. Việc đã mở mà **chưa merge** thì `aw sync` (điểm xuất
phát đổi, việc chấm lại từ `plan`), hay bỏ việc rồi mở lại. Việc **đã merge** thì không cần làm gì.
Ở `v2.0.0.dev14`, `v2.0.0.dev15`, việc chưa tới `implement` thì đừng `aw sync`: nó sẽ kẹt ([vì sao](sau-khi-merge.md#4-khi-nhánh-đích-đi-tiếp)); bỏ việc rồi mở lại. Từ `v2.0.0.dev16` đã sửa.

### Một phiên, nhiều việc

- Phiên mở ở checkout chính **gắn với một việc** từ lúc bạn giao việc, hay từ lúc bạn gõ `/aw <tên việc>` để làm tiếp một việc đã có. Đóng rồi mở lại bằng
  `claude --continue` thì vẫn ở việc đó. Phiên mới chưa ở việc nào: gõ `/aw` để xem tên các việc.
- Nhánh đích của việc là nhánh checkout chính đang đứng. Muốn nhánh khác thì nói luôn trong lời: `/aw … , vào nhánh release-2`.
- Đã gắn thì agent bị xét như ở trong worktree, dù nó đứng ở thư mục nào: không sửa được mã ở checkout chính cho tới khi việc xong hay bị huỷ.
  Muốn sửa việc khác lúc đó thì mở một phiên nữa; hai phiên làm hai việc khác nhau được.
- Phiên chưa gắn thì engine không can thiệp: checkout chính vẫn là chỗ làm việc bình thường của bạn, kể cả khi engine không chạy được.
- Mở phiên thẳng ở worktree của việc như trước cũng được.

### Khi nào không nên dùng `aw`

Mỗi việc đi qua đủ các stage; không có đường tắt cho việc gấp. Sự cố đang làm hỏng production thì sửa theo cách bình thường của nhóm, rồi mở một
việc `bugfix` để thêm test và rà lại. Đổi một chữ trong tài liệu cũng không cần `aw`.

## Bốn lệnh của bạn trong phiên

| Gõ | Để |
|---|---|
| `/aw` | xem gói đang chờ bạn; không có gì chờ thì xem việc đang ở đâu, tới lượt ai |
| `/aw <mã> <lời>` | quyết một mục: `/aw Q-1 30 phút`, `/aw FIND-1 sửa`, `/aw DEC-1 B vì …`, `/aw REQ-2 chỉ nhận chữ số` (đổi yêu cầu), `/aw rủi ro cao`, `/aw phát hành không: chưa cần`, `/aw bỏ nguồn 2`, `/aw tiếp` |
| `/aw <lời>` không mở đầu bằng mã | giao việc: trước khi bạn duyệt work item, lời thành nguồn của bạn; sau đó là lời nói thêm, agent phải xử lý trước mọi thứ khác ([Nói thêm giữa chừng](#nói-thêm-giữa-chừng)) |
| `/aw dừng`, `/aw tiếp`, `/aw huỷ việc: <lý do>` | cho việc nghỉ; chạy tiếp; bỏ hẳn việc này |
| `/aw cứ viết đi` | khỏi trả lời các câu agent hỏi trước: dùng luôn các giả định nó đã ghi |
| `/aw-approve [mã]` | duyệt cả gói đang chờ |
| `/aw-reject <lý do>` | trả gói đang chờ lại |
| `/aw-reject design: <lý do>` | rút dấu đã duyệt của đúng artifact đó, kể cả khi không có gói nào chờ (`work-item`, `requirements`, `design`…) |
| `/aw-rule` | xem các luật bạn đã đặt; `/aw-rule <điều bạn muốn>` đặt một luật, `/aw-rule bỏ <số>` thu hồi ([Đặt luật](#đặt-luật)) |

- **Giao việc.** Trước khi bạn duyệt work item, lời sau `/aw` không mở đầu bằng mã được ghi đúng từng chữ thành một nguồn
  của bạn, như `aw source add` ở terminal; nói thêm lần nữa là thêm một nguồn. Câu hỏi thì không ghi; lời dưới ba chữ không ghi
  trừ khi kết thúc bằng dấu chấm. Số di động, email… bị che theo `## PII masking` của lời khai, và bạn thấy đúng chữ đã lưu.
  Ghi nhầm thì gõ `/aw bỏ nguồn <số>` trước khi duyệt work item. Muốn nói chuyện với agent mà không ghi gì thì gõ thường,
  không qua `/aw`.
- **Mỗi lời nhắn một lệnh.** Dán hai lệnh `/aw…` cùng lúc thì engine chặn, không ghi lệnh nào, và liệt kê để bạn gõ lần lượt. Lệnh nằm dưới một câu
  khác thì lời nhắn vẫn tới agent, nhưng lệnh không được đọc; bạn thấy một dòng `chưa ghi`.
- Chữ bạn gõ được engine đọc ngay lúc bạn bấm Enter, trước khi agent được gọi. Ghi được thì agent làm tiếp luôn; không ghi
  được (mã sai, mã cũ, lời giống secret) thì lệnh bị chặn và bạn thấy lý do.
- **Mã** (`D25F`) là dấu vân của đúng nội dung trong gói. Nội dung đổi thì mã đổi, nên không duyệt nhầm bản cũ.
- `/aw-approve` không kèm mã chỉ có hiệu lực khi gói đó đã hiện trong chính phiên này và nội dung chưa đổi. Merge và đường lui
  luôn cần gõ mã.
- Khi có gói chờ, agent phải in nó nguyên văn ở cuối câu trả lời; engine đối chiếu từng chữ lúc agent dừng và bắt in lại một
  lần nếu thiếu. Vẫn thiếu thì bạn thấy một dòng bảo gõ `/aw`.
- Muốn gõ khi agent đang chạy một lệnh: nếu thấy “agent đang chạy một lệnh” thì bấm Esc rồi gõ lại.
- **Câu hỏi không bị ghi.** Sau một mã, lời kết thúc bằng `?`, bắt đầu bằng “tại sao”, “vì sao”, “sao”, “giải thích”, hay (từ hai
  chữ trở lên) kết thúc bằng “gì”, “vậy”, “nào”, “sao”, “không”, “chưa”, “đâu”, “đâu rồi” được coi là câu hỏi: agent trả lời, không
  ghi gì. Đúng là câu trả lời thì gõ lại, thêm dấu chấm ở cuối: `/aw Q-1 không cần gì.`
- “ok”, “duyệt”, “đúng rồi”, “giữ nguyên” sau mã một yêu cầu hay quyết định không đổi gì: duyệt thì gõ `/aw-approve`. Chọn phương
  án thì phải có `vì`: `/aw DEC-1 B vì <lý do>`.
- **Trả lại phải gõ hai lần.** Lời đổi một yêu cầu, quyết định hay task qua `/aw` chưa ghi ngay: engine nói sẽ trả lại gì, bạn gõ
  lại y hệt (ngay lệnh kế, cùng phiên) thì mới làm. Từ `implement` trở đi nó còn nói sẽ mất dấu duyệt nào.
- **Gõ không dấu cũng được** cho các từ lệnh: `/aw Q-1 giu`, `/aw FIND-1 sua`.
- **Lỡ từ chối:** khi agent chưa sửa file, gõ `/aw-approve` để xem mã, rồi `/aw-approve <mã>` để duyệt đúng bản đó.
- Việc đã merge thì không mở lại bằng `/aw` hay `/aw-reject`; muốn đổi thì mở việc mới.
- Lệnh ghi được một phần rồi mới lỗi thì bạn thấy `CHƯA ghi hết`, kèm mục đã ghi và mục chưa; gõ lại lệnh để ghi nốt.

### Agent hỏi trước khi viết yêu cầu

Sau khi bạn duyệt phạm vi, agent có thể hỏi bạn **một lượt, tối đa ba câu**, rồi mới viết yêu cầu. Nó chỉ hỏi điều mà chỉ bạn biết (cho ai dùng, vì sao, thế nào là đạt), hay chỗ
nguồn tự mâu thuẫn. Không có gì phải hỏi thì nó viết luôn.

```text
CẦN LỜI CỦA BẠN
  Q-1           Khoá bao lâu?
                tạm giả định: khoá 15 phút
                đúng như giả định thì gõ: /aw Q-1 giữ

GÕ TIẾP
  /aw Q-1 <trả lời>             trả lời một mục
  /aw cứ viết đi                thôi hỏi, dùng các giả định trên
```

`/aw cứ viết đi` ghi các giả định làm câu trả lời, dưới tên bạn. Gõ câu đó trước khi agent hỏi thì nó không hỏi trước nữa. Câu nảy ra sau đó đi cùng gói duyệt yêu cầu.

### Nói thêm giữa chừng

Phạm vi đã duyệt rồi mà bạn đổi ý, muốn hỏi, muốn dừng: cứ gõ `/aw <lời>`, bằng lời thường. Engine giữ lời đó đúng từng chữ (`DIR-1`, `DIR-2`…) và **không giao việc gì khác cho agent, cũng
không duyệt gì, cho tới khi lời đó được đọc**.

Agent nói lời bạn thuộc loại nào, và bạn thấy một dòng, để bắt lỗi nếu nó hiểu nhầm:

```text
> /aw khoá sau 3 lần thôi, 5 lần là nhiều quá
aw · đã ghi lời bạn (DIR-1). Agent xem nó đụng gì rồi mới làm tiếp.

aw · hiểu lời bạn (DIR-1) là đổi ý, đụng REQ-1. Không đúng thì gõ: /aw DIR-1 <nói lại>
```

| Hiểu là | Chuyện gì xảy ra |
|---|---|
| câu hỏi | không đổi gì; agent trả lời |
| đổi ý | việc quay về chỗ sớm nhất bị đụng, agent sửa đúng phần đó rồi trình bạn, có trước và sau |
| một nguồn mới | lời thành nguồn của việc; bạn duyệt lại phạm vi |
| tạm dừng | việc nghỉ tới khi bạn gõ `/aw tiếp` |
| huỷ việc | bạn thấy gói “huỷ việc này”, gõ mã thì mới huỷ |
| một việc khác | không làm ở đây; agent đưa bạn dòng để mở việc mới |

**Đổi ý khi đã có task xong** thì engine hỏi trước, kèm cái giá. Agent được phản biện một câu. Chưa có task nào xong bị đụng thì không hỏi, agent sửa luôn.

```text
CHỜ BẠN DUYỆT · đổi ý này làm lại việc đã xong
  lời bạn       “khoá sau 3 lần thôi, 5 lần là nhiều quá”
  tôi hiểu      đổi REQ-1
  mất dấu       yêu cầu, thiết kế
  làm lại       TSK-1, TSK-2
  agent nghĩ    Người gõ nhầm sẽ bị khoá nhiều hơn.

GÕ TIẾP
  /aw-approve                   đồng ý, làm lại những thứ trên
  /aw DIR-1 <nói lại>           tôi hiểu chưa đúng ý bạn
  /aw-reject <lý do>            thôi, giữ như cũ
```

Bản sửa theo lời bạn hiện trước và sau ở đầu gói. Mục bạn nói tới mà agent không đổi thì có dòng `!` nói ra. Đổi một task mà yêu cầu, thiết kế vẫn thế thì không có gói riêng:
kế hoạch task không chờ bạn duyệt.

```text
CHỜ BẠN DUYỆT · một mã duyệt cả gói
  theo lời bạn  “khoá sau 3 lần thôi, 5 lần là nhiều quá” (DIR-1)
  trước         REQ-1: Khoá sau 5 lần sai
                REQ-1: Sau 5 lần sai liên tiếp, tài khoản bị khoá.
                REQ-1: lần sai thứ 5 thì khoá
  sau           REQ-1: Khoá sau 3 lần sai
                REQ-1: Sau 3 lần sai liên tiếp, tài khoản bị khoá.
                REQ-1: lần sai thứ 3 thì khoá
```

**Không phải đổi gì** cũng có thể xảy ra, ví dụ bạn đổi ý rồi lại thôi. Agent giữ nguyên bản đang có và bạn là người xác nhận điều đó; task đã xong không phải làm lại:

```text
CHỜ BẠN DUYỆT · giữ nguyên như đang có
  lời bạn       “thôi, cứ giữ khoá theo IP”
  lời trước     “bỏ khoá theo IP đi” (DIR-1)
  tôi hiểu      nói về REQ-1
  kết quả       không đổi chữ nào: agent thấy bản đang có đã đúng ý bạn

GÕ TIẾP
  /aw-approve                   đúng, giữ nguyên
  /aw DIR-2 <phải đổi gì>       chưa đúng, agent phải sửa
```

**Dừng, tiếp, huỷ** thì engine tự hiểu, không qua agent:

- `/aw dừng`, hay `/aw dừng: <lý do>` (`tạm dừng` cũng được): agent không làm gì nữa, và phiên mới mở sau đó cũng biết việc đang nghỉ và vì sao. Không mất dấu duyệt nào. Lời bạn nói trong lúc nghỉ được giữ,
  agent đọc khi việc chạy tiếp. `/aw tiếp` thì chạy tiếp từ đúng chỗ cũ. PR đang mở thì chưa biết việc đang nghỉ: đừng merge nó.
- `/aw huỷ việc`, hay `/aw huỷ việc: <lý do>`: gói huỷ hiện ngay và luôn cần gõ mã. Huỷ rồi thì không làm tiếp. Nhánh, hồ sơ và worktree còn nguyên.
- Huỷ khi PR đang mở: [cổng trên pull request](cong-pr.md) chỉ thấy điều đã đẩy lên `origin`. PR do engine mở, và mã chưa đổi từ đó, thì engine đẩy dấu huỷ ngay khi bạn gõ mã. Không thì gói huỷ in dòng
  `! git push origin …` cho bạn chạy: chưa đẩy thì cổng vẫn mở. Đóng PR là việc của bạn; gói in địa chỉ nếu engine biết.
- Huỷ nhầm thì gõ `/aw tiếp` hai lần.

```text
> /aw huỷ việc: khách không cần nữa

CHỜ BẠN DUYỆT · huỷ việc này
  lời bạn       “huỷ việc: khách không cần nữa”
  sẽ dừng       mọi stage; thay đổi không được merge
  còn giữ       nhánh aw/2026-11-30-khoa-tai-khoan, hồ sơ, worktree

GÕ TIẾP
  /aw-approve DF20              huỷ việc này
  /aw-reject <lý do>            không huỷ
  /aw DIR-1 <nói lại>           tôi hiểu chưa đúng ý bạn

> /aw-approve DF20
aw · đã huỷ việc này. Nhánh, hồ sơ và worktree còn nguyên; đổi ý thì gõ /aw tiếp.
```

Vài điều nên biết:

- **Nói lại, để sửa cách hiểu hay để thêm chi tiết:** `/aw DIR-1 <nói lại>` nối lời mới vào lời cũ và agent đọc lại cả lời. Nó vẫn hiểu như cũ thì engine nói ra, và gói đang chờ cũng ghi vậy:
  `aw · vẫn hiểu lời bạn (DIR-1) là đổi ý, đụng REQ-1, như trước khi bạn nói lại.` Bạn chỉ thêm chi tiết thì thế là đúng; bạn đang sửa nó thì nói lại rõ hơn. Agent đã sửa xong theo lời cũ thì gõ `/aw <lời>` mới.
- **Đổi hẳn ý định sửa:** ở terminal, `python3 aw/aw.py reject DIR-1 <lý do>` để không làm theo lời đó nữa.
- **Hai lời trái nhau** thì cả hai được giữ, agent làm theo lời sau. Có task đã xong bị đụng thì gói hỏi của lời này in cả lời kia.
- Câu hỏi (kết thúc bằng `?`…) và lời dưới ba chữ không có dấu chấm chỉ gửi cho agent, không được giữ. Đang gỡ xung đột với nhánh đích cũng vậy.
- `/aw REQ-1 <lời>` vẫn như cũ: engine tự hiểu, không qua agent, và trả yêu cầu đó lại.
- Việc đã merge hay đã huỷ không nhận lời mới; mở việc khác.

### Đặt luật

Luật là điều bạn nói một lần để không phải nói lại. Có ba loại:

| Loại | Ví dụ | Tác dụng | Hết hiệu lực |
|---|---|---|---|
| ràng buộc | `ràng buộc: không thêm thư viện mới` | agent thấy nó ở mọi gói; agent rà đọc thay đổi với từng ràng buộc, chỗ trái là phát hiện mức chặn | khi bạn thu hồi |
| tự quyết | `tự quyết: phát hiện nên sửa → bỏ qua` | máy hay agent quyết thay bạn các phát hiện mức nên sửa, hay đặt dấu lưu bền | khi bạn thu hồi |
| uỷ quyền | `uỷ quyền: phạm vi, yêu cầu, thiết kế` | máy duyệt thay các artifact đó ở **đúng một việc** | khi việc xong, hay khi bạn thu hồi |

Nói bằng lời thường thì agent viết lời đó thành một dòng như trên; gõ thẳng một dòng như trên thì engine đọc luôn, không gọi agent. Cách nào cũng vậy: engine hiện lại nó
hiểu gì, bạn duyệt thì luật mới có hiệu lực.

```text
> /aw-rule phát hiện nhỏ thì tự bỏ qua, ghi lý do
aw · đã giữ nguyên văn lời bạn, chưa có luật nào. Agent viết nó thành luật rồi trình bạn duyệt.

aw · 2026-11-30-khoa-tai-khoan   luật mới, chưa có hiệu lực
  Lời bạn   : “phát hiện nhỏ thì tự bỏ qua, ghi lý do”
  Tôi hiểu  : tự quyết · phát hiện nên sửa → bỏ qua
  Áp cho    : mọi việc của repo này, tới khi bạn thu hồi
  Không đụng: phát hiện mức chặn; mức rủi ro; merge; phát hành
  Thử       : trong việc này nó sẽ bỏ qua: FIND-2, FIND-3

GÕ TIẾP
  /aw-approve                   đúng ý, cho hiệu lực
  /aw-rule <nói lại>            chưa đúng
  /aw-reject                    bỏ, không đặt luật

Mã 7C1E
```

- **Luật không bao giờ quyết thay bạn:** merge, phát hành, đường lui, báo cáo rà, lời chấp nhận, mức rủi ro, ngoại lệ, lời khai, file hàng rào, mã nhạy cảm, phụ thuộc
  mới, sự cố. Nói một câu như vậy thì engine từ chối và nói vì sao.
- **Uỷ quyền vẫn dừng và hỏi bạn** khi: có nguồn do người ngoài viết; phạm vi dựa vào ticket hay tài liệu chứ không phải lời bạn gõ
  (nhãn tin cậy của chúng do agent ghi, bạn duyệt phạm vi thì nhãn mới có giá trị cho các bước sau); phạm vi có dữ liệu cá nhân đã che; còn câu hỏi chặn hay lời báo `ALERT`; agent thấy việc rủi ro cao; yêu cầu
  xin bỏ một bước; bạn đã từ chối artifact đó hay đã mở lại bước đó trong việc này; hay phiên của agent tự chấm artifact đó dù lời khai có lệnh chấm. Gói chờ bạn khi đó có một dòng nói vì sao. Uỷ quyền yêu cầu
  hay thiết kế cũng là bạn chốt việc này rủi ro thường. Thư viện mới mà thiết kế thêm vào thì vẫn chờ bạn xác nhận ở `implement`.
- **Lời khai chưa có lệnh chấm** (`Judge`) thì agent tự chấm bài của nó, và phần uỷ quyền không ai khác đọc. Màn hình duyệt luật uỷ quyền nói rõ điều này.
- **Xem lại điều luật đã quyết:** `aw next` nói ngay lúc quyết; báo cáo rà có bảng `Decided by rules`, và gói duyệt báo cáo liệt kê từng dòng. Đổi một mục: `/aw FIND-1 sửa`. Làm lại
  một artifact luật đã duyệt: `/aw-reject requirements: <lý do>`.
- `/aw-rule bỏ 1` có hiệu lực ngay, không hỏi lại. Điều luật đó đã quyết vẫn giữ.
- Luật mới và gói của việc cùng chờ thì `/aw-approve` phải kèm mã, để biết bạn duyệt cái nào. `/aw-reject <lý do>` khi đó bỏ luật, không đụng gói của việc.
- Luật áp cho phát hiện của báo cáo đúng như lúc nó được rà. Báo cáo đổi sau đó thì phải rà lại rồi luật mới quyết.
- Đặt hai luật tự quyết trái nhau ở hai máy không nối mạng thì không luật nào quyết, tới khi bạn thu hồi một. `aw rule` nói đó là hai luật nào.
- Luật nằm ở nhánh `aw-records` của repo, nên mọi máy và mọi việc cùng thấy, và ai đẩy được lên repo cũng đọc được. Đừng viết điều riêng tư vào luật.

### Gõ `/aw` kèm gì

Không chắc thì gõ `/aw` trống: nó không đổi gì, chỉ in chỗ đang đứng và dòng phải gõ tiếp.

| Đang ở đâu | Gõ |
|---|---|
| Checkout chính, vừa `/aw-setup` xong | `/aw` để đọc lời khai, rồi `/aw-approve <mã>` như dòng cuối nó in. Muốn đổi: `/aw <điều muốn đổi>` |
| Checkout chính, muốn giao việc | `/aw <việc bạn muốn>`, bằng lời thường: `/aw cho phép số có đuôi bất kỳ, trừ 00` |
| Có gói chờ, bạn đồng ý | `/aw-approve`, hay `/aw-approve <mã>` nếu gói ghi thế |
| Có gói chờ, bạn muốn đổi một mục | `/aw <mã của mục> <lời>`, như `/aw REQ-2 chỉ nhận chữ số` |
| Đang làm dở mà bạn đổi ý, hay muốn dừng | `/aw <lời>`; `/aw dừng` |
| Engine nói `lời bạn vừa nói (DIR-1) chưa được xử lý` | `/aw`: agent đọc lời đó, rồi trình lại gói |
| Đã làm xong điều engine nhờ (merge, sửa môi trường) | `/aw tiếp` |
| Engine nói `CHƯA đẩy được nhánh` hay `CHƯA mở được PR` | sửa theo lý do nó nêu, rồi `/aw tiếp` để engine thử lại |
| `/aw` nói việc đã xong | làm các dòng nó liệt kê (cập nhật checkout chính, gỡ worktree); không còn gì phải duyệt |

### Chữ của Claude Code trông như lỗi

Các dòng sau do Claude Code in, engine không đổi được chữ. Phần cần đọc là câu tiếng Việt đi kèm.

| Bạn thấy | Nghĩa là |
|---|---|
| `… operation blocked by hook`, ngay sau khi bạn gõ `/aw` hay `/aw-approve` | Bình thường. Engine đã đọc lệnh và trả lời ngay, không cần gọi agent; câu trả lời nằm ngay dưới dòng đó. Chỉ khi câu đó có chữ “chưa ghi” hay “chưa duyệt” thì lệnh mới chưa có tác dụng |
| Agent bị `permission denied`, hay một lời từ chối của `aw guard` | Hook chặn một thao tác ngoài luật của stage và nói cách làm đúng. Agent tự làm theo, bạn không phải làm gì |
| Claude Code hỏi bạn có cho sửa file không, ở `implement` | Câu hỏi quyền của Claude Code, không phải dấu duyệt của việc. Cho hay không cũng không thay `/aw-approve` |
| `401`, hay bảo `/login` | Phiên chưa đăng nhập Claude. Gõ `/login`, rồi gõ lại lệnh vừa rồi |

### Một phiên mẫu

Các dòng `>` là bạn gõ; phần dưới là chữ engine trả, lấy từ kịch bản chạy tự động trên bản engine đóng gói (người được thay
bằng JSON của hook).

```text
(agent dừng và in gói ở cuối câu trả lời; engine đối chiếu từng chữ)

> /aw-approve
aw · đã duyệt gói AFB7

> /aw
aw · 2026-11-30-khoa-tai-khoan   stage: require (2/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  yêu cầu       REQ-1 Khoá sau 5 lần sai
                ngoài phạm vi: 1 đoạn của nguồn, lý do ở requirements.md
                rủi ro: thường (chỉ đổi luồng đăng nhập)
                Q-1 Khoá bao lâu?
                  tạm giả định: khoá 15 phút

ĐỌC Ở ĐÂU
  docs/aw/2026-11-30-khoa-tai-khoan/requirements.md
  docs/aw/2026-11-30-khoa-tai-khoan/open-questions.md

TỰ KIỂM
  ! git show c248232

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw REQ-1 <điều muốn đổi>     đổi một mục
  /aw-reject <lý do>            chưa đúng, làm lại

Mã 8B8F

> /aw REQ-1 khoá sau 3 lần sai, không phải 5
aw · chưa ghi gì. Lời này sẽ TRẢ LẠI requirements: “REQ-1: khoá sau 3 lần sai, không phải 5”. Đúng ý thì gõ lại y hệt; muốn duyệt thì gõ /aw-approve.

> /aw REQ-1 khoá sau 3 lần sai, không phải 5
aw · đã từ chối `requirements`; agent gọi `aw next` để sửa theo lý do

> /aw-approve 8B8F
aw · CHƯA duyệt: mã 8B8F không phải của gói đang chờ

…engine in lại gói mới, với yêu cầu đã đổi (“REQ-1 Khoá sau 3 lần sai”) và mã A152…

> /aw-approve A152
aw · đã duyệt gói A152

…thiết kế: `/aw` rồi `/aw-approve`, cùng cách…

> /aw
aw · 2026-11-30-khoa-tai-khoan   stage: verify (6/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  báo cáo rà    phán quyết: merge được
                đạt: REQ-1
                máy chạy đạt: e2e (1 lượt)
  FIND-1        TSK-1 khai phần mã rộng: khớp 1 file, đổi 0 (`src/app/**`)
                duyệt gói là bỏ qua 1 mục nên sửa này; muốn sửa thì gõ: /aw FIND-1 sửa
  chấp nhận     duyệt gói này là chấp nhận kết quả. Người yêu cầu là người khác thì gõ:
                /aw chấp nhận <tên>: <lời>

ĐỌC Ở ĐÂU
  docs/aw/2026-11-30-khoa-tai-khoan/review/1.md

TỰ KIỂM
  ! python3 tests/run.py .aw/junit.xml
  REQ-1: lần sai thứ 3 thì khoá

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw FIND-1 sửa                đổi một mục
  /aw-reject <lý do>            chưa đúng, làm lại

Mã CCA3

…duyệt báo cáo, rồi quyết phát hành: `/aw phát hành không: chưa cần`…

> /aw-approve
aw · CHƯA duyệt: gói này luôn cần gõ mã
(engine in lại gói ngay dưới, có mã 8BB7)

> /aw-approve 8BB7
aw · đã duyệt gói 8BB7
```

### Khi hook hỏng thì gõ ở terminal

Lệnh trong phiên bị chặn với câu “engine lỗi”, hay không có chữ nào hiện ra, thì làm ở terminal của bạn, trong worktree của
việc:

| Trong phiên | Ở terminal |
|---|---|
| `/aw` | `python3 aw/aw.py show` (hay `show --package`) |
| `/aw <việc bạn muốn>` | `python3 aw/aw.py source add <tên việc>` |
| `/aw-approve` | `python3 aw/aw.py approve <artifact>`, `confirm <mục>`, `accept`, `read-sensitive`, `set <id> <trường> <giá trị>` |
| `/aw-reject <lý do>` | `python3 aw/aw.py reject <artifact> <lý do>` |
| `/aw Q-1 …` | `python3 aw/aw.py answer Q-1` |
| `/aw <lời>`, `/aw dừng`, `/aw huỷ việc` khi phạm vi đã duyệt | `python3 aw/aw.py say "<lời>"` |
| `/aw-rule`, `/aw-rule <dòng>`, `/aw-rule bỏ <số>` | `python3 aw/aw.py rule`, `rule add "<dòng>"`, `rule drop <số>` |

`show` in đúng tên lệnh và các dòng sẽ được hỏi. File hook bị mất hay sửa thì `python3 aw/aw.py adapter claude` ghi lại, rồi
mở phiên mới.

### Báo khi việc chờ bạn

Rời máy mà muốn biết lúc agent dừng chờ mình thì đặt biến môi trường `AW_NOTIFY` bằng một lệnh của bạn, trước khi mở Claude Code:

```text
export AW_NOTIFY='notify-send aw'
```

- Khi một lượt của agent kết thúc mà việc đang chờ bạn, engine chạy lệnh đó một lần cho mỗi gói. Lời báo là đối số cuối, ví dụ
  `aw · 2026-12-30-khoa-tai-khoan: chờ bạn duyệt ở require (2/8)`.
- Lời báo có tên việc và stage, không có mã duyệt: muốn duyệt thì phải mở gói ra đọc. Lệnh gửi ra ngoài máy thì tên việc cũng đi theo.
- Lệnh không qua shell, nên không dùng được `|` hay `$BIẾN`; cần thế thì đặt chúng vào một script rồi gọi script. Quá 10 giây thì engine bỏ.
- Lệnh hỏng thì phiên hiện một dòng `aw · không báo ra ngoài được`, và lượt của agent vẫn kết thúc bình thường.

### Giới hạn chống giả

Trong worktree của việc, agent không ghi được dấu của bạn: tool `Skill` với lệnh của người, `claude -p`, `aw person` và sửa file dấu đều bị chặn.
Ngoài worktree, hay từ mã test mà agent viết, một agent cố tình vẫn giả được; mức này ngang với giả terminal, không kém hơn,
cũng không hơn. Chỉ chữ ký mới chặn được.

`/aw`, `/aw-approve`, `/aw-reject` đã chạy bằng JSON của hook và bằng `claude -p` thật (tới báo cáo rà); `/aw-rule` mới chạy bằng JSON của hook. Việc người gõ tay ở một
phiên tương tác còn đang được thử.

## Chấm và rà bằng Claude Code

Mỗi lượt chấm và lượt rà phải do một agent khác làm, không phải phiên đã viết. `aw init` thấy `claude` trong `PATH` thì khai sẵn ba lệnh, và
`aw next` tự chạy chúng:

```
## Agent commands
- Judge: `python3 aw/aw.py agent claude judge`
- Judge isolated: `python3 aw/aw.py agent claude judge-isolated`
- Review: `python3 aw/aw.py agent claude review`
```

- Mã của ba lệnh nằm trong engine từ `v2.0.0.dev12`; không phải chép file nào. Repo đang khai `python3 tools/agent/claude.py …` thì bản đã chép vẫn chạy.
- Cần `claude` đã đăng nhập. Đăng nhập nhập tay có thể hết hạn giữa chừng: Claude Code cảnh báo và bảo chạy `claude setup-token` cho
  việc chạy không cần người.
- Agent chấm và agent rà chỉ đọc được: công cụ đọc file và lệnh shell chỉ đọc. Lệnh `aw`, ghi file, commit đều bị chặn; lượt chấm cô lập không có
  công cụ gì. Mô hình là bản bạn đặt trong Claude Code.
- **Khai `none`, hay lệnh hỏng** (sập, quá giờ, kết quả sai khuôn hai lần): `aw next` dừng ở bước `session`. Bạn mở một phiên Claude Code mới ở
  worktree của việc, gõ `/aw-judge`, đợi nó báo đã lưu kết quả, rồi quay lại phiên cũ gõ `/aw`. Claude Code
  không trả lời (mất mạng, quá tải, hết hạn mức) thì engine tự thử thêm hai lần, cách nhau 10 giây và 60 giây, trước khi dừng; vẫn hỏng thì sửa
  nguyên nhân rồi gõ `/aw tiếp` để lệnh được chạy lại. Các lỗi khác: [Khi `aw` kẹt hay hỏng](khi-engine-hong.md).
- Engine không phân biệt được phiên chấm với phiên đã viết: kết quả nộp tay có dấu `manual` và gói cho bạn in cảnh báo.

## Dự án cần cài phụ thuộc: `## Worktree setup`

Engine chạy test ở những cây chỉ có file git giữ: worktree của việc, và cây tạm của điểm xuất phát. Phụ thuộc nằm ngoài git (`node_modules`, `.venv`)
thì khai cách cài trong `aw/repo.md`, mỗi dòng một lệnh:

```
## Worktree setup
- `npm ci`
```

- Chạy một lần cho mỗi điểm xuất phát ở worktree, trước task đầu tiên, và ở mỗi cây tạm. `aw init` tự điền khi thấy lock file của npm, pnpm, yarn, bun.
- Hỏng thì việc dừng ở bước của bạn, nói lệnh nào và vì sao. Thứ lệnh tạo ra phải nằm trong `.gitignore`.
- Việc cần **thêm** một gói mới thì agent không tự cài được (guard chỉ cho lệnh đã khai). Bạn gõ ngay trong phiên, sau dấu `!`: `! npm install <gói>`; lệnh đó cập nhật
  cả lock file lẫn worktree, rồi nhắn agent làm tiếp.
- Dự án Python cài bằng `pip install -e .`: test ở worktree sẽ import mã của checkout đã cài, không phải mã của việc. Cho mỗi cây một môi trường riêng:
  `python3 -m venv .venv`, `.venv/bin/pip install -e .`, và gọi test bằng `.venv/bin/python -m pytest …`.

## Những chỗ dễ dính lần đầu

- **`implement` chạy từng task theo trình tự:** `aw task start TSK-n` → sửa mã → khai file ngoài phần `Code` của
  task ở `## Outside plan` của `change.md` → `aw task done` (engine tự commit mã của task rồi chạy cách chứng minh).
  Bỏ `task start` thì `CAP-implement-03` chặn và trừ bộ đếm lỗi.
- **Khuôn máy đọc:** ở `design.md`, gạch đầu dòng của `## Existing code` mở bằng đường dẫn trong backtick; ở
  `task-plan.md`, `Based on` chỉ nhận `DEC-n`, và `Proof` phải là đúng một dòng lệnh của `implement` trong lời khai hay
  `manual`, không phải câu văn; `Risk` và `Release` là trường chỉ người ghi, để `none` trong nháp;
  `## Performance impact` của báo cáo rà phải mở bằng `none`, kèm lý do và một con trỏ, khi không yêu cầu nào có
  `Target`. Mỗi lỗi engine đều nói rõ, sửa một lượt là xong.
- **Một phiên agent cho một việc:** hai phiên cùng làm một việc ghi đè nhau. Quy trình chỉ bảo vệ phạm vi của việc, không bảo vệ nhánh
  đích: phiên chưa gắn với việc nào vẫn sửa được mã ở checkout chính.

`aw start` ghi vào worktree `.claude/settings.local.json` và trong `.claude/commands/`: `aw-judge.md`, `aw.md`, `aw-approve.md`, `aw-reject.md`, `aw-rule.md` (đã thêm vào exclude của git, nên không bị commit) và dấu vân của chúng ở `.aw/adapter/<tên>.json`.
Việc bắt đầu bằng bản engine cũ thì chạy `python3 aw/aw.py adapter claude` để có các lệnh mới; lệnh cũ `/aw` nay làm thay thì bị gỡ, trừ file bạn đã sửa. Nhánh đích chưa có
`aw/aw.py` thì không sinh `.claude/`; có rồi thì chạy `aw adapter claude`. File bị xoá hay sửa thì `aw next` cảnh báo
(không chặn); `aw adapter claude` ghi lại.

Settings đó đặt hạn chờ của `Bash` là 90 phút, vì một `aw next` có thể chạy cả bộ test rồi một lượt rà, và cho phép sẵn lệnh engine, bốn lệnh xem git,
ghi nháp: Claude Code không hỏi bạn từng lần. Sửa mã ở `implement` vẫn hỏi, trừ khi bạn chuyển phiên sang chế độ tự nhận sửa đổi.

Ở checkout chính, `aw init` (và `aw start`, `aw adapter claude`) ghi `/aw-setup`, `/aw`, `/aw-approve`, `/aw-reject`, `/aw-rule` cùng bốn hook vào settings của riêng bạn; phần
bạn đã có trong file đó được giữ. Settings đó cho phép sẵn lệnh engine, lệnh xem git và ghi nháp, và nâng hạn chờ **tối đa** của `Bash` lên 90 phút; hạn mặc định giữ nguyên.
Các file này chỉ ở máy bạn. Đồng đội vừa clone repo, hay repo vừa lên bản engine mới, thì chạy `python3 aw/aw.py adapter claude` một lần ở checkout chính rồi **mở phiên mới**.

## Phát hành (`Release: yes`)

`aw` không phát hành và không hoàn tác; nó chỉ hỏi kết quả. Trước khi bắt đầu việc, `aw/repo.md` (đã duyệt, trên
nhánh đích) phải khai hai lệnh trong `## Commands`; thiếu một lệnh thì cổng trước merge không mở:

| Stage | Kind | Lệnh làm gì | `Report` |
|---|---|---|---|
| deploy | release | nhận thêm một đối số cuối là sha của commit merge, ghi `aw-release/1` | đuôi `.json`, tối đa một dòng |
| operate | signals | ghi `aw-signals/1` | đuôi `.json` |

```json
{"format": "aw-release/1", "status": "pending", "commit": "<sha đầy đủ>", "version": "v1.2.0",
 "at": "2026-12-16T08:00:00Z", "note": "..."}
```

- `status`: `pending`, `success`, `failed`, `rolled-back`. `pending` không cần trường nào khác; `success`, `failed`
  cần `commit`, `version`, `at`; `rolled-back` cần `at`, `note`.
- Bản được phát hành phải chứa commit đã merge (được thêm commit nâng phiên bản, hay gộp nhiều thay đổi).
- Lệnh không biết kết quả (mất mạng, chưa đăng nhập) thì thoát khác 0, đừng ghi `pending` hay `failed`.
- Trong vòng: ghi `Environment` và `## Rollback` → người `aw set head Release yes`, `aw confirm rollback`, merge →
  phát hành ở ngoài → `aw next` hỏi kết quả → `operate`. Người quyết hoàn tác (`aw set OPS-n Rollback yes`) thì
  việc chỉ xong khi lệnh `release` báo `rolled-back`. Trình tự từng bước và thông báo của engine:
  `docs/guide/sau-khi-merge.md`.

## Hook chặn gì

`aw guard` chạy trước mọi lệnh gọi tool của một phiên đang làm một việc: phiên mở ở worktree, hay phiên ở checkout chính đã gắn với việc. Ba hook nữa (`UserPromptExpansion`, `UserPromptSubmit`, `Stop`) chỉ phục vụ
lệnh của bạn; agent không gọi được `aw person`.

| Tool | Luật |
|---|---|
| Đọc file, tìm file, tool không đụng gì | cho |
| Ghi file | `plan`…`breakdown`, `deploy`, `operate`: chỉ `.aw/draft/<tên>/`. `verify`: chỉ `review/<n>.md` trong đó. `implement`: nháp và mã. Phiên chấm, phiên rà: thêm file kết quả `.aw/judge/<tên>/<lượt>.result.json` mà gói bảo ghi. Không bao giờ: `.claude/`, `aw/`, `docs/aw/`, `.git/`, `.aw/` |
| Bash | một lệnh đơn (không `;` `&` `|` `>` `<` `$` backtick, ngoặc, xuống dòng ngoài nháy): `aw …`, `python3 aw/aw.py …`, `git status`/`diff`/`log`/`show`, hoặc lệnh chỉ đọc (`ls`, `cat`, `head`, `tail`, `wc`, `grep`, `stat`, `pwd`). `aw …` trần được viết lại thành `python3 aw/aw.py …`. Lệnh dự án đi qua `aw run -- <lệnh>`. Không cho `aw person`, `aw publish`, `aw forge`, `aw rule add`, `aw rule drop` |
| WebFetch | chỉ URL nằm dưới `Ref` của một nguồn trong `## Sources`, hay `Where` của `## Extra sources` |
| WebSearch, MCP, tool mới | chặn, trừ khi `## Agent tools` mở |
| Skill | như tool mới |
| Vào, ra worktree | phiên ở checkout chính: chỉ vào đúng worktree của việc; ra thì phải giữ worktree lại |
| Subagent | cho; tool của subagent chịu cùng luật |

Khi máy đang chờ người, hay việc đã xong, chỉ còn đọc và lệnh `aw`. Phiên chấm do engine gọi thì chỉ còn đọc. Lời từ chối luôn là một câu chỉ cách làm đúng; agent làm theo.
`aw guard` gãy thì từ chối và nói rõ (không bao giờ cho qua).

## Mở thêm tool: `## Agent tools`

Mục không bắt buộc của `aw/repo.md`; đổi nó thì người duyệt lại như mọi phần khác. Engine đọc lời khai ở **điểm xuất phát của
việc**, nên sửa `aw/repo.md` trong worktree của việc không có tác dụng. Với việc đang chạy: sửa trên nhánh đích, duyệt (`/aw` rồi `/aw-approve <mã>` ở checkout chính),
đẩy lên `origin`, rồi `aw sync` ở việc đó (việc quay về `plan`). Ở `v2.0.0.dev14`, `v2.0.0.dev15`, việc chưa tới `implement` thì đừng `aw sync`: nó sẽ kẹt ([vì sao](sau-khi-merge.md#4-khi-nhánh-đích-đi-tiếp)); bỏ việc rồi mở lại. Từ `v2.0.0.dev16` đã sửa.

```
## Agent tools

| Stage | Tool |
|---|---|
| design | WebSearch |
| all | mcp__context7__* |
```

`Stage` là một stage hay `all`; `Tool` là tên tool, được `*` ở cuối. Mục này chỉ mở `WebSearch` và các tool MCP/plugin;
không mở được ghi file, `shell` hay `fetch`.

## Giới hạn

- Hook chỉ nạp lúc phiên bắt đầu; dấu vân chỉ cho biết file còn nguyên, không chứng minh phiên đã nạp.
- Nếu lệnh hook không khởi động được (không có `python3`, thiếu `aw/aw.py`), Claude Code **chặn tool** (POC 5), nên không có chuyện tool chạy không có hook. `aw start` vẫn không sinh `.claude/` khi thiếu `aw/aw.py`, để người biết lý do ngay từ đầu.

## Ví dụ trọn luồng

Từ một repo Node chưa có `aw` đến lúc agent bắt đầu làm việc đầu tiên. Dòng `>` là bạn gõ. Chữ engine trả lấy từ kịch bản chạy tự động trên bản engine đóng gói
(`test_e2e_from_init_to_the_first_work_only_by_hooks`: người được thay bằng JSON của hook, phần của agent làm tay), chỉ bỏ bớt các mục lặp lại (dấu `…`) và
rút gọn đường dẫn thư mục.

**1. Cài.** Tải engine rồi chạy `init`, theo mục [Cài đặt](cai-dat-va-loi.md#cài-đặt):

```text
$ python3 aw.pyz init
- đã tạo aw/repo.md (nhánh `aw/setup`)
- đã commit aw/aw.py (nhánh `aw/setup`)
- đã commit .gitattributes: PR gập các file `docs/aw/**` engine sinh ra
- đã ghi `/aw` và các lệnh của nó cho checkout này (chỉ ở máy bạn): mở phiên Claude Code mới ở đây rồi gõ `/aw-setup`, hay `/aw` khi repo đã cài
…
```

**2. Điền lời khai.** Mở phiên Claude Code mới ở checkout đó, gõ `/aw-setup`. Agent điền, thử lệnh và hỏi bạn. Lúc nào cũng gõ `/aw` xem được còn thiếu gì:

```text
> /aw
aw · lời khai còn 1 chỗ phải điền hay sửa, chưa duyệt được:
  aw/repo.md:18: còn chỗ `TODO` chưa điền
Gõ /aw-setup: agent điền tiếp.
```

**3. Duyệt lời khai.**

```text
> /aw
aw · cài đặt   lời khai của repo (`aw/repo.md`, nhánh `aw/setup`)

CHỜ BẠN DUYỆT · một mã duyệt cả lời khai

  Production code
    - `src/**`

  Commands
    | Stage | Kind | Command | Report |
    |---|---|---|---|
    | implement | test | `node --test --test-reporter=junit --test-reporter-destination=.aw/junit.xml` | `.aw/junit.xml` |
    | verify | e2e | `node --test e2e/smoke.test.js` | none |
  …

CHÚ Ý
  `sast`: chưa khai lệnh nên stage `implement` của mọi việc sẽ dừng lại; khai lệnh ở `### Group commands`, hay tắt ở `### Disabled groups` kèm lý do
  …

GÕ TIẾP
  /aw-approve A2E0   duyệt; engine ghi dấu và commit lời khai
  /aw <điều muốn đổi>   bảo agent sửa

Mã A2E0 là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi.

> /aw-approve A2E0
aw · đã duyệt lời khai: đã ghi 20 dấu và commit 4b6a433f68dc
```

Mục `CHÚ Ý` không chặn việc duyệt, nhưng việc đầu tiên sẽ dừng ở `implement` vì nó. Xử lý ngay lúc này thì rẻ hơn.

**4. Merge `aw/setup`** vào nhánh đích: agent mở PR, bạn merge, rồi kéo nhánh đích về checkout.

**5. Giao việc.** Mở phiên mới ở checkout chính (phiên cũ có từ trước khi cài thì chưa có hook):

```text
> /aw Đếm được số chữ trong một câu tiếng Việt
aw · đã giữ lời bạn. Agent tạo việc từ lời đó rồi làm tiếp ở phiên này; Claude Code hỏi cho vào worktree thì bấm đồng ý.
```

Agent đặt tên, chạy `aw start 2026-12-28-dem-so --asked` (lời bạn thành nguồn 1, đúng từng chữ), rồi vào worktree nằm cạnh repo.

**6. Xem các việc.** Ở một phiên khác tại checkout chính, muốn biết các việc đang ở đâu:

```text
> /aw
aw · các việc của repo này:
  2026-12-28-dem-so · plan (1/8): tới lượt agent
      gõ /aw 2026-12-28-dem-so để làm nó ở phiên này, hay mở phiên ở /home/ban/shop.aw/2026-12-28-dem-so
Việc mới: gõ /aw <việc bạn muốn>
```

Từ đây agent tự lặp `next` → làm → `save`. Gõ `/aw` lúc nó đang làm thì thấy:

```text
> /aw
aw · plan (1/8): tới lượt agent. Bạn chưa phải làm gì; agent làm tiếp.
```

**7. Các gói chờ bạn.** Agent dừng ở mỗi chỗ cần bạn và in gói; quyết bằng `/aw-approve`, `/aw <mã> <lời>`, `/aw-reject` như [phiên mẫu](#một-phiên-mẫu) ở trên. Việc tới
`done` khi mọi stage đạt.
