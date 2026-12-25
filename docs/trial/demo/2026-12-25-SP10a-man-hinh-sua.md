# Màn hình các chỗ sửa sau lượt rà SP10a (2026-12-25)

Theo D-212: người xem trước khi viết mã. Một agent mới rà cả nhánh và tìm ra các lỗi dưới đây. Lỗi không đổi thứ gì bạn thấy hay gõ đã
sửa rồi (cuối file). Mười mục này đổi màn hình hoặc cách hiểu lời bạn gõ, nên **chưa viết mã**.

Cái gì thật: phần **Hiện nay** là đầu ra chạy được, chép từ lượt rà. Cái gì không: phần **Sau khi sửa** dựng tay theo đề xuất, mã 4 ký
tự ghi `····` vì chưa tính được.

## 1. Câu hỏi và nhận xét bị ghi thành quyết định

| Bạn gõ | Hiện nay | Sau khi sửa (đề xuất) |
|---|---|---|
| `/aw Q-1 là gì vậy` | ghi câu trả lời “là gì vậy” | không ghi, agent trả lời bạn |
| `/aw Q-1 tại sao lại hỏi câu này` | ghi làm câu trả lời | không ghi |
| `/aw Q-1 giải thích thêm đi` | ghi làm câu trả lời | không ghi |
| `/aw REQ-1 nghĩa là gì` | **từ chối cả bản yêu cầu** | không ghi |
| `/aw REQ-1 ok` (hay `duyệt`, `đúng rồi`, `giữ nguyên`) | **từ chối cả bản yêu cầu** | chưa ghi, nhắc gõ `/aw-approve` |
| `/aw DEC-1 B có ổn không` | chọn B, lý do “có ổn không” | không ghi |
| `/aw DEC-1 B nhanh hơn` | chọn B | chưa ghi, nhắc gõ `vì <lý do>` như màn hình đã ghi |
| `/aw Q-1 không` · `/aw Q-1 30 phút` | ghi câu trả lời | giữ nguyên |

Lời được đọc là câu hỏi khi: kết thúc bằng `?`; hoặc bắt đầu bằng “tại sao”, “vì sao”, “sao”, “giải thích”; hoặc có từ hai chữ trở lên
và kết thúc bằng “gì”, “vậy”, “nào”, “sao”, “không”, “chưa”, “đâu”, “đâu rồi”. Kết thúc bằng dấu chấm thì không bao giờ là câu hỏi.

Màn hình khi đọc ra câu hỏi:

```text
aw · chưa ghi gì: đọc như câu hỏi, agent trả lời. Là câu trả lời thì gõ lại, thêm dấu chấm ở cuối.
```

Cái giá: câu trả lời thật như `/aw Q-1 không cần gì` phải gõ lại có dấu chấm.

## 2. Đổi một yêu cầu khi việc đã đi xa

**Hiện nay:** ở `implement`, gõ `/aw REQ-1 …` là rút dấu duyệt yêu cầu ngay, việc quay về `require`.

**A (đề xuất):** hỏi trước, gõ lại đúng câu đó mới làm.

```text
aw · CHƯA ghi: việc đang ở implement. Đổi REQ-1 thì mất dấu duyệt yêu cầu và phải đi lại từ require; task đã xong
     có thể phải làm lại. Chắc thì gõ lại đúng câu đó.
```

**B:** để nguyên, làm ở SP10b (lát “đổi ý”).

## 3. Gói yêu cầu không nói bạn đang duyệt việc bỏ `design`

**Hiện nay:** màn hình 4 bạn đã duyệt (INV-008) không có chữ nào về việc bỏ `design`, dù bản yêu cầu bỏ nó.

**Sau khi sửa:**

```text
CHỜ BẠN DUYỆT · một mã duyệt cả gói
  yêu cầu       bỏ design: Lỗi của engine với luật đã ghi (INV-008 nói "ở điểm xuất phát"; INV-014 nói thứ ở điểm
                xuất phát thì dùng bản ở đó); cách sửa tự nhiên là một — checker so `base.commit` với điểm xuất phát
                của việc, báo bằng thông điệp kèm lệnh chạy lại — không có lựa chọn kỹ thuật đáng thành quyết định.
                REQ-1 Sau khi điểm xuất phát đổi, INV-008 đòi chạy lại test tái hiện ở điểm xuất phát hiện thời
                REQ-2 Hành vi cũ giữ nguyên khi điểm xuất phát chưa đổi
                REQ-3 Luật và spec nói rõ "điểm xuất phát" là điểm xuất phát hiện thời của việc
```

## 4. Gói dài cắt mất cảnh báo và giả định

**Hiện nay** (8 yêu cầu, 9 câu hỏi): Q-7 mất giả định, Q-8 và Q-9 biến mất, cảnh báo “lượt chấm làm bằng tay” cũng mất, và dòng cắt
chỉ sai file:

```text
                Q-7 Câu hỏi 7?
                … và 5 dòng nữa trong requirements.md
```

**Sau khi sửa:** cảnh báo lên đầu; cảnh báo, việc bỏ stage và câu hỏi còn mở (kèm giả định) **không bao giờ bị cắt**; chỉ danh sách
yêu cầu bị cắt khi quá dài.

```text
  yêu cầu       ! lượt chấm requirements làm bằng tay dù lời khai có lệnh chấm; tự đọc kỹ
                REQ-1 Khoá sau 5 lần sai
                …
                REQ-8 Yêu cầu 8
                ngoài phạm vi: 1 đoạn của nguồn, lý do ở requirements.md
                rủi ro: thường (chỉ đổi luồng đăng nhập)
                Q-1 Câu hỏi 1?
                  tạm giả định: giả định 1
                …
                Q-9 Câu hỏi 9?
                  tạm giả định: giả định 9
```

(Dấu `…` ở hai chỗ trên là tôi viết gọn trong tài liệu này; màn hình thật in đủ.)

## 5. Ghi được một phần mà báo “chưa ghi”

**Hiện nay:** git lỗi giữa chừng khi duyệt thiết kế: màn hình nói `đã ghi: không có` trong khi dấu của DEC-1, DEC-2 đã ghi. Lỗi ở chỗ
khác thì nói hẳn `CHƯA ghi gì` dù FIND-1 đã ghi.

**Sau khi sửa** (dùng cho cả `/aw-approve` và `/aw-reject`, đọc từ chính các dấu đã ghi):

```text
aw · CHƯA ghi hết: git commit lỗi (index.lock đã có). Đã ghi: DEC-1, DEC-2. Chưa ghi: design.
     Gõ lại lệnh để ghi phần còn lại.
```

## 6. Phát hành đang chờ hay đã hỏng mà báo “không có gì chờ bạn”

**Hiện nay:** `aw next` nói chờ người, nhưng `/aw` im lặng, hook `Stop` cho agent dừng, `aw show --package` in `không có gì chờ bạn`.

**Sau khi sửa:**

```text
aw · 2026-11-30-khoa-tai-khoan   stage: deploy (7/8)

CẦN BẠN LÀM
  đã merge, chưa có kết quả phát hành: người phát hành (hay chờ hệ thống triển khai) rồi gõ `/aw tiếp`

GÕ TIẾP
  /aw tiếp                      khi bạn làm xong
```

## 7. Lời tự do có secret vẫn tới agent

**Hiện nay:** `/aw khoá của tôi là ghp_…` đi thẳng tới agent, không nói gì. Spec §5.2 bảo phải chặn.

**Sau khi sửa** (agent không được gọi):

```text
aw · CHƯA ghi: lệnh giống một secret nên không ghi (không in lại)
```

## 8. `/aw-reject` mở lại việc đã merge xong

**Hiện nay:** việc đã merge và xong, gõ `/aw-reject tên biến chưa đẹp` thì báo cáo rà bị rút, việc quay về `verify`.

**Sau khi sửa** (`/aw <mã> …` đổi một mục cũng từ chối như vậy):

```text
aw · CHƯA ghi: việc này đã merge. Muốn đổi thì mở việc mới.
```

## 9. Agent in sai gói lần thứ hai

**Hiện nay:** dù agent in một khối giả mang đúng mã, bạn chỉ thấy `aw · gói 8B8F đang chờ bạn; gõ /aw để xem`.

**Sau khi sửa:**

```text
aw · agent in không đúng gói ····: đừng dựa vào khối nó vừa in. Gõ /aw để xem gói thật.
```

## 10. Lý do của phụ thuộc mới bị cắt ở 100 ký tự

**Sau khi sửa:** in trọn, xuống dòng, như lý do ngoại lệ bạn đã duyệt hôm trước.

## Đã sửa rồi, không đổi màn hình

| Lỗi | Sửa |
|---|---|
| **Nghiêm trọng:** đổi giả định hay thêm câu hỏi mà mã không đổi, nên duyệt được bản chưa thấy | mã tính cả mọi dòng đã hiện |
| Gói bị giấu trong chú thích HTML, hay kèm lời cãi lại, vẫn tính là đã hiện | chỉ tính khi câu trả lời **kết thúc** bằng đúng khối đó (spec §5.3) |
| Hook `Stop` không chạy được thì chặn luôn lượt của agent | hook này không bao giờ trả mã chặn |
| Console không phải UTF-8 làm méo chữ, hay để lệnh lọt mà không ghi | đọc lệnh của người bằng UTF-8 |

## Người xem nói gì

“duyệt” — cả mười mục theo đề xuất, mục 2 theo cách A (D-218).

## Sau khi có mã (2026-12-25)

Theo D-212: chạy lại đúng các tình huống trên mã đã sửa (bản `38915f9`), chép đầu ra bằng script. Mỗi mục khớp bản đã duyệt. Hai chỗ
bản duyệt không nói tới: với yêu cầu hay quyết định, câu báo ở mục 1 nói “điều muốn đổi” thay cho “câu trả lời”; và mục 4 cắt danh sách
yêu cầu khi có 30 yêu cầu, giữ đủ 9 câu hỏi.

### Mục 1: `/aw Q-1 là gì vậy`

```text
aw · chưa ghi gì: đọc như câu hỏi, agent trả lời. Là câu trả lời thì gõ lại, thêm dấu chấm ở cuối.
```

### Mục 1: `/aw REQ-1 nghĩa là gì`

```text
aw · chưa ghi gì: đọc như câu hỏi, agent trả lời. Là điều muốn đổi thì gõ lại, thêm dấu chấm ở cuối.
```

### Mục 1: `/aw REQ-1 ok`

```text
aw · CHƯA ghi: muốn duyệt thì gõ /aw-approve; muốn đổi `REQ-1` thì nói rõ đổi gì
```

### Mục 2, lần đầu

```text
aw · CHƯA ghi: việc đang ở implement. Đổi REQ-1 thì mất dấu duyệt yêu cầu và phải đi lại từ require; task đã xong
     có thể phải làm lại. Chắc thì gõ lại đúng câu đó.
```

### Mục 2, gõ lại đúng câu đó

```text
aw · đã từ chối `requirements`; agent gọi `aw next` để sửa theo lý do
```

### Mục 3

```text
aw · 2026-11-30-khoa-tai-khoan   stage: require (2/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  yêu cầu       bỏ design: Sửa một chỗ, cách sửa tự nhiên là một nên không có lựa chọn kỹ thuật nào đáng thành quyết
                định, và phần còn lại giữ nguyên như cũ.
                REQ-1 Khoá sau 5 lần sai
                ngoài phạm vi: 1 đoạn của nguồn, lý do ở requirements.md
                rủi ro: thường (chỉ đổi luồng đăng nhập)
                Q-1 Khoá bao lâu?
                  tạm giả định: khoá 15 phút

ĐỌC Ở ĐÂU
  docs/aw/2026-11-30-khoa-tai-khoan/requirements.md
  docs/aw/2026-11-30-khoa-tai-khoan/open-questions.md

TỰ KIỂM
  ! git show a970db6

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw REQ-1 <điều muốn đổi>     đổi một mục
  /aw-reject <lý do>            chưa đúng, làm lại

Mã 0DEB là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.
```

### Mục 4

```text
aw · 2026-11-30-khoa-tai-khoan   stage: require (2/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  yêu cầu       ! lượt chấm require-contextual làm bằng tay dù lời khai có lệnh chấm; tự đọc kỹ
                REQ-1 Khoá sau 5 lần sai
                REQ-2 Yêu cầu 2
                REQ-3 Yêu cầu 3
                REQ-4 Yêu cầu 4
                REQ-5 Yêu cầu 5
                REQ-6 Yêu cầu 6
                REQ-7 Yêu cầu 7
                … và 23 dòng nữa trong requirements.md
                ngoài phạm vi: 1 đoạn của nguồn, lý do ở requirements.md
                rủi ro: thường (chỉ đổi luồng đăng nhập)
                Q-1 Câu hỏi 1?
                  tạm giả định: giả định 1
                Q-2 Câu hỏi 2?
                  tạm giả định: giả định 2
                Q-3 Câu hỏi 3?
                  tạm giả định: giả định 3
                Q-4 Câu hỏi 4?
                  tạm giả định: giả định 4
                Q-5 Câu hỏi 5?
                  tạm giả định: giả định 5
                Q-6 Câu hỏi 6?
                  tạm giả định: giả định 6
                Q-7 Câu hỏi 7?
                  tạm giả định: giả định 7
                Q-8 Câu hỏi 8?
                  tạm giả định: giả định 8
                Q-9 Câu hỏi 9?
                  tạm giả định: giả định 9

ĐỌC Ở ĐÂU
  docs/aw/2026-11-30-khoa-tai-khoan/requirements.md
  docs/aw/2026-11-30-khoa-tai-khoan/open-questions.md

TỰ KIỂM
  ! git show 4de57f5

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw REQ-1 <điều muốn đổi>     đổi một mục
  /aw-reject <lý do>            chưa đúng, làm lại

Mã C962 là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.
```

### Mục 5

```text
aw · CHƯA ghi hết: git commit lỗi (index.lock đã có). Đã ghi: DEC-1, DEC-2. Chưa ghi: design.
     Gõ lại lệnh để ghi phần còn lại.
```

### Mục 6

```text
aw · 2026-11-30-khoa-tai-khoan   stage: deploy (7/8)

CẦN BẠN LÀM
  đã merge, chưa có kết quả phát hành: người phát hành (hay chờ hệ thống triển khai) rồi gõ `/aw tiếp`

GÕ TIẾP
  /aw tiếp                      khi bạn làm xong
```

### Mục 7

```text
aw · CHƯA ghi: lệnh giống một secret nên không ghi (không in lại)
```

### Mục 8 (`/aw-reject` sau khi merge)

```text
aw · CHƯA ghi: việc này đã merge. Muốn đổi thì mở việc mới.
```

### Mục 9

```text
aw · agent in không đúng gói 9715: đừng dựa vào khối nó vừa in. Gõ /aw để xem gói thật.
```

### Mục 10

```text
aw · 2026-11-30-khoa-tai-khoan   stage: implement (5/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phụ thuộc mới left-pad 1.3.0
                lý do của agent: Sửa một chỗ, cách sửa tự nhiên là một nên không có lựa chọn kỹ thuật nào đáng thành
                quyết định, và phần còn lại giữ nguyên như cũ.

ĐỌC Ở ĐÂU
  docs/aw/2026-11-30-khoa-tai-khoan/change.md

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw-reject <lý do>            chưa đúng, làm lại

Mã D1FC là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.
```
