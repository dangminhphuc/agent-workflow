# Bản ghi demo W-1 — trang kiểm tra số điện thoại Việt Nam (2026-12-24)

Làm theo `docs/trial/QUY-TRINH-demo-phong-van.md`. Đây là buổi đầu tiên; quy trình đó được viết ra từ chính buổi này.
Màn hình ở mục 3 chép nguyên văn từ bản ghi phiên bằng script, chỉ rút gọn đường dẫn nhà thành `~/`. Đọc mục 3 từ trên xuống là xem lại
đúng những gì người dùng đã thấy.

## 1. Buổi demo này là gì

| | |
|---|---|
| Thử điều gì | Giải pháp 6 (D-211): người quản lý chỉ dùng 4 lệnh trong phiên agent |
| Việc | “Tao trang kiem tra sdt viet nam”, làm thật từ lúc giao tới lúc merge |
| Người | đóng vai chính mình: người quản lý |
| Agent | làm việc thật, đồng thời đóng vai engine |
| Thật | repo `~/github/kiem_tra_sdt`, 10 commit, 14 test, Chrome, merge vào `main`, mã duyệt tính từ nội dung |
| Không thật | chưa có hook hay engine nào canh: agent vừa tính mã vừa nhận duyệt, vừa viết mã vừa rà. Lệnh gõ không có `/` vì chưa cài |

## 2. Một việc đi qua mắt người dùng

| Stage | Người thấy | Người gõ | File sinh ra (`docs/aw/W1/`) |
|---|---|---|---|
| plan | Trong và ngoài phạm vi, nơi làm | giao việc, từ chối, đổi ý, `aw-approve 1404` | `pham_vi.md`, `nhat_ky.md` |
| require | 7 yêu cầu, 4 giả định, mức rủi ro | đổi REQ-2, `aw-approve D25F` | `yeu_cau.md` |
| design | Hình trang, 3 quyết định | `aw-approve A351` | `thiet_ke.md` |
| breakdown, implement | Hai dòng tiến độ | không gõ gì | `ke_hoach.md`, mã, test |
| verify | Kết quả từng yêu cầu, 2 phát hiện nhỏ | `aw-approve AE8E` | `bao_cao_ra.md` |
| deploy | Điều kiện merge, đường lui | `aw-approve 18EC` | `ban_giao.md` |

**Số đo:** 77 phút từ lượt đầu tới lúc xong, trong đó agent làm khoảng 8 phút; phần còn lại là người đọc, nghĩ hoặc vắng mặt. Người gõ 17
lượt: 9 lượt là quyết định (1 giao việc, 1 từ chối, 2 đổi ý, 5 duyệt), 6 lượt để hỏi, 2 lượt để xem. Tức gần một nửa số lượt gõ là do
màn hình chưa nói đủ, hoặc người muốn biết đang ở đâu.

## 3. Toàn bộ buổi demo

### Lượt 1 · chưa có việc · xem

```text
› aw
```

Chưa có việc nào đang mở, nên tôi xem backlog thật để bạn có thông tin mà giao (chỉ đọc).

```text
aw · trạng thái
  Việc đang mở : không có
  Luật         : chưa có
  Uỷ quyền     : không có
  PR, issue    : không có cái nào đang mở
  Chờ bạn      : giao việc
```

**Backlog của engine v2** (theo `PROGRESS.md` và D-198):

| # | Việc | Vì sao đáng làm |
|---|---|---|
| 1 | Giữ kết quả chấm khi kéo nhánh đích về mà nội dung không đổi | Hiện phải chấm lại dù không có gì mới |
| 2 | Cho một việc sửa lỗi khai nhiều test tái hiện | Hiện chỉ khai được một test |
| 3 | `aw task done` kiểm xem cách chứng minh có phủ đủ task không | Task có thể được báo xong khi chưa chứng minh hết |

Tôi chưa ước lượng độ lớn của từng việc; phần đó làm ở plan.

**Hai việc trên engine thật vẫn đang chờ bạn:** duyệt lời khai trên `v2` (vừa đổi khi ghim `dev11`) và chạy `claude setup-token`. Cả hai không cản phiên này.

Bạn có thể:

- chọn trong backlog: `aw 1`
- giao việc khác: `aw <mục tiêu>`, kèm tên repo
- đặt luật trước: `aw-rule <luật>`

Tôi chưa làm gì cho tới khi bạn giao.

---

### Lượt 2 · plan · quyết

```text
› aw Tao trang kiem tra sdt viet nam
```

```text
aw · đã nhận việc W-1            stage: plan  (1/8)
```

**Phạm vi chờ bạn duyệt**

- **Việc:** Trang kiểm tra số điện thoại Việt Nam (tính năng mới)
- **Nguồn:** lời bạn, nguyên văn "Tao trang kiem tra sdt viet nam"
- **Nơi làm:** repo mới `~/github/kiem-tra-sdt`, nhánh đích `main`

| Trong phạm vi | Ngoài phạm vi |
|---|---|
| Một trang web: nhập một số, báo hợp lệ hay không, kèm lý do | Số có đang hoạt động không, chủ là ai, có phải số rác không |
| Nhận số di động và cố định, viết dạng `0…`, `+84…` hoặc `84…`, có dấu cách, chấm, gạch | Kiểm hàng loạt, API, đăng nhập |
| Số di động thì cho biết nhà mạng cấp số ban đầu | |
| Chạy hoàn toàn trong trình duyệt, không gửi số đi đâu | |

**Hai chỗ tôi tự suy ra, bạn xem kỹ:**

1. "Kiểm tra" tôi hiểu là đúng định dạng và thuộc nhà mạng nào, không phải tra chủ số hay số rác.
2. Bạn chưa nói làm ở đâu, nên tôi đề xuất một repo mới. Repo này chưa được tạo.

```text
  aw-approve AC21       duyệt phạm vi này, tôi sang viết yêu cầu
  aw-reject <lý do>     sai hướng, tôi viết lại
  aw <điều muốn đổi>    thêm, bớt, đổi nơi làm
```

> **Quan sát:** Agent tự suy ra hai điều và nói rõ là tự suy ra. Nó không hỏi trang này cho ai dùng; điều đó lộ ra ở lượt 7.

---

### Lượt 3 · plan · quyết

```text
› aw-reject "repo khong duoc chua ky tu -"
```

```text
aw · W-1 bị từ chối, đã sửa      stage: plan  (1/8)
  Lý do : "repo khong duoc chua ky tu -"
  Mã AC21 hết hiệu lực
```

**Chỉ đổi một chỗ:**

| | Trước | Sau |
|---|---|---|
| Nơi làm | `~/github/kiem-tra-sdt` | `~/github/kiem_tra_sdt` |

Phần còn lại giữ nguyên: kiểm một số di động hoặc cố định, báo hợp lệ hay không kèm lý do, số di động thì kèm nhà mạng cấp số ban đầu, chạy trong trình duyệt. Không tra chủ số, số rác, không kiểm hàng loạt. Repo vẫn chưa được tạo.

Tôi chỉ áp dụng lý do này cho repo của W-1. Nếu muốn mọi repo sau này đều vậy, bạn đặt luật: `aw-rule tên repo không chứa ký tự -`.

```text
  aw-approve BDB7       duyệt phạm vi này, tôi sang viết yêu cầu
  aw-reject <lý do>     vẫn chưa đúng
  aw <điều muốn đổi>    thêm, bớt
```

> **Quan sát:** Người nói một luật chung (“repo không được chứa `-`”) nhưng bằng một lệnh cho một việc. Agent mời đặt thành luật; người không dùng.

---

### Lượt 4 · plan · quyết

```text
› aw them dieu kien phai ket thuc bang so 9
```

```text
aw · đã ghi chỉ đạo cho W-1      stage: plan  (1/8)
  Lời bạn   : "them dieu kien phai ket thuc bang so 9"
  Ảnh hưởng : đổi phạm vi; chưa có dấu duyệt nào bị mất
  Mã BDB7 hết hiệu lực
```

**Tôi hiểu là số điện thoại phải kết thúc bằng 9.** Phạm vi đổi như sau, phần còn lại giữ nguyên:

| | Trước | Sau |
|---|---|---|
| Kết quả | Hợp lệ hoặc không | Đạt hoặc không đạt |
| Điều kiện | Đúng là số Việt Nam | Đúng là số Việt Nam **và** kết thúc bằng 9 |

Ví dụ với cách tôi định báo lý do:

| Số nhập | Kết quả | Lý do |
|---|---|---|
| `0912 345 679` | Đạt | |
| `0912 345 678` | Không đạt | Đúng là số Việt Nam, nhưng không kết thúc bằng 9 |
| `0912 34` | Không đạt | Thiếu chữ số |

**Tôi lưu ý một lần:** phần lớn số Việt Nam thật sẽ bị báo "không đạt". Vì vậy tôi tách lý do như trên, để người dùng không hiểu nhầm là số của họ sai.

```text
  aw-approve 1404                  duyệt phạm vi này, tôi sang viết yêu cầu
  aw ý tôi là tên repo             nếu "kết thúc bằng 9" là nói tên repo
  aw-reject <lý do>                vẫn chưa đúng
```

> **Quan sát:** Đổi ý khi đang chờ duyệt: chỉ một phần đổi, mã cũ mất hiệu lực. Agent phản biện đúng một lần.

---

### Lượt 5 · plan · hỏi

```text
› aw tai sao la 1404
```

`1404` không có nghĩa gì riêng. Nó là 4 ký tự đầu của mã băm SHA-256 tính từ nội dung phạm vi, lần này tình cờ toàn chữ số.

**Nó để chắc rằng bạn duyệt đúng bản bạn vừa đọc.** Nội dung đổi thì mã đổi, nên mã cũ không dùng được nữa:

| Mã | Ứng với bản |
|---|---|
| `AC21` | Repo tên `kiem-tra-sdt` |
| `BDB7` | Đổi repo thành `kiem_tra_sdt` |
| `1404` | Thêm điều kiện kết thúc bằng 9 |

Nếu bây giờ bạn gõ `aw-approve BDB7`, tôi phải từ chối, vì bản đó chưa có điều kiện số 9.

**Giới hạn:** mã này chỉ chống duyệt nhầm bản, không chống agent tự duyệt. Trong demo tôi vừa tính mã vừa nhận duyệt; ở bản thật, hook phải làm việc đó.

```text
aw · W-1                         stage: plan  (1/8)
  Câu hỏi này không đổi phạm vi, mã 1404 vẫn còn hiệu lực
  Chờ bạn : aw-approve 1404, aw-reject <lý do>, hoặc aw <điều muốn đổi>
```

> **Quan sát:** **Vướng 2.** Người không biết mã là gì, vì màn hình chưa bao giờ giải thích.

---

### Lượt 6 · plan → require · quyết

```text
› aw-approve 1404
```

Đã ghi duyệt phạm vi. Tôi tạo repo, lưu phạm vi đã duyệt, đồng thời tra kế hoạch đánh số hiện hành để viết yêu cầu cho đúng.

```text
aw · W-1 đã duyệt phạm vi        stage: require  (2/8)
  Đã tạo repo kiem_tra_sdt, nhánh main và nhánh việc aw/W1
```

**Yêu cầu chờ bạn duyệt** (mức rủi ro tôi đề xuất: thường)

| Mã | Yêu cầu |
|---|---|
| REQ-1 | Nhập số, bấm nút hoặc Enter; trang báo Đạt hoặc Không đạt, không đạt thì kèm đúng một lý do |
| REQ-2 | `0…`, `+84…`, `84…`, có hay không có dấu cách, chấm, gạch: cùng một số thì cùng kết quả |
| REQ-3 | Di động: 10 chữ số, đầu số có trong bảng; hiện nhà mạng cấp số ban đầu |
| REQ-4 | Cố định: 11 chữ số tính cả số 0, đúng một trong 63 mã vùng |
| REQ-5 | Số đúng và kết thúc bằng 9 thì Đạt; không thì Không đạt, nói rõ số vẫn đúng |
| REQ-6 | Số sai thì chỉ đúng chỗ sai: chưa nhập, ký tự lạ, thiếu hoặc thừa số, đầu số không có |
| REQ-7 | Mở được khi không có mạng, không gửi gì ra ngoài |

**Không có câu hỏi nào chặn.** Tôi tạm giả định bốn điều sau, bạn đổi được bất cứ lúc nào:

| Mã | Giả định | Vì sao |
|---|---|---|
| G-1 | 113, 1800, 1900 và số di động 11 số cũ: không đạt | Không phải số di động hay cố định hiện hành |
| G-2 | Số đã chuyển mạng vẫn hiện nhà mạng cũ | Chỉ nhìn đầu số thì không biết được |
| G-3 | Nhận cả mã vùng cũ sau sáp nhập tỉnh | Mã cũ [vẫn chạy song song](https://nhandan.vn/ocop/ma-vung-dien-thoai-co-dinh-sau-khi-sap-nhap-tinh-thanh-pho-post891641.html) cho tới khi Bộ thông báo |
| G-4 | Chưa nhận đầu số mới 095 và 075 | Báo chỉ nói [sẽ khai thác](https://viettimes.vn/viet-nam-co-them-mang-di-dong-pottel-dau-so-075-post207044.html), chưa thấy nguồn nói đã chạy |

**Chỗ chưa chắc nhất:** bảng đầu số và độ dài số cố định lấy từ Wikipedia và báo, chưa đối chiếu được văn bản gốc của Bộ. Hai trang Wikipedia còn ghi khác nhau (10 và 11 chữ số); tôi theo bản tiếng Việt, có tính số 0 đầu.

Máy bạn chưa đặt danh tính git chung, nên tôi dùng lại tên và email của repo `agent-workflow`, chỉ cho repo này.

```text
  aw-approve 7C91       duyệt yêu cầu và mức rủi ro, tôi sang thiết kế
  aw G-4 nhận cả 095    đổi một giả định (ví dụ)
  aw-reject <lý do>     chưa đúng, tôi viết lại
```

---

### Lượt 7 · require · hỏi

```text
› dang phong van tao truoc khi ghi ra file dung khong
```

**Không hẳn. Tôi viết trước rồi mới đưa bạn duyệt, chứ chưa phỏng vấn bạn.**

| File | Ghi lúc nào | Trạng thái |
|---|---|---|
| `pham_vi.md`, `nhat_ky.md` | Sau khi bạn gõ `aw-approve 1404` | Đã commit |
| `yeu_cau.md` | **Trước** khi hỏi bạn | Bản nháp trên đĩa, chưa commit; bạn duyệt thì mới commit |

Tôi cũng tự điền bốn giả định G-1 đến G-4 thay vì hỏi. Cách đó đỡ tốn lượt của bạn, nhưng tôi đã bỏ qua một điều chỉ bạn mới biết và có thể làm đổi cả trang:

> **Q-1: Trang này cho ai dùng, và vì sao số phải kết thúc bằng 9?**

Ví dụ:

- **Lọc số đẹp để mua bán:** kết quả nên là "số đẹp" hay "không", và có thể bạn sẽ cần thêm đuôi khác ngoài 9.
- **Điều kiện của một chương trình, như khuyến mãi:** nên ghi "đủ điều kiện" hay "không", và có thể chỉ cần số di động.
- **Chỉ để thử quy trình này:** giữ nguyên yêu cầu như đang viết.

```text
aw · W-1                         stage: require  (2/8)
  aw Q-1 <trả lời>      tôi sửa yêu cầu theo câu trả lời, mã 7C91 có thể đổi
  aw phỏng vấn trước    tôi hỏi từng câu cho tới khi đủ, rồi mới viết lại
  aw-approve 7C91       bỏ qua Q-1, duyệt yêu cầu như hiện tại
```

> **Quan sát:** **Vướng 5.** Người tưởng agent phỏng vấn mình *trước khi* viết ra file. Thực tế agent viết nháp trước, tự điền bốn giả định, rồi mới trình. Q-1 cũng không được trả lời cho tới hết việc.

---

### Lượt 8 · require · hỏi

```text
› Phai duyet tung muc, khong duoc duyet 1 lan hay sao
```

Duyệt một lần là đủ: `aw-approve 7C91` duyệt cả gói, gồm 7 yêu cầu, 4 giả định và mức rủi ro. Tôi đánh mã từng mục chỉ để bạn chỉ đúng chỗ khi muốn đổi, không phải để duyệt từng cái.

**Nếu bạn muốn ít lần dừng hơn nữa** thì uỷ quyền cho W-1:

| Bạn gõ | Bạn còn dừng ở đâu |
|---|---|
| `aw-approve 7C91` | thiết kế, báo cáo rà, merge |
| `aw-rule uỷ quyền yêu cầu và thiết kế của W-1` | báo cáo rà, merge |

Với cách thứ hai, tôi tự duyệt gói này và bản thiết kế. Nhật ký ghi là "agent, theo luật 1", không ghi tên bạn, và uỷ quyền hết hạn khi W-1 xong. Bạn vẫn xen vào bằng `aw …` lúc nào cũng được.

Merge thì không uỷ quyền được, nên lần cuối luôn là bạn.

```text
aw · W-1                         stage: require  (2/8)
  Chưa ghi duyệt gì; gói 7C91 vẫn đang chờ bạn
```

> **Quan sát:** **Vướng 1.** Màn hình liệt kê từng mục có mã, nên người tưởng phải duyệt từng mục.

---

### Lượt 9 · require · hỏi

```text
› neu muon dieu chinh 1  yeu thi sao
```

Gõ `aw`, kèm mã yêu cầu và điều muốn đổi:

| Muốn | Bạn gõ, ví dụ |
|---|---|
| Sửa | `aw REQ-4 không cần nhận số cố định` |
| Thêm | `aw thêm yêu cầu: có nút xoá ô nhập` |
| Bỏ | `aw bỏ REQ-7` |
| Hỏi trước khi đổi | `aw REQ-3 vì sao phải có bảng đầu số` |

Không nhớ mã thì cứ nói bằng lời, tôi tự tìm mục liên quan. Không chắc bạn nói mục nào thì tôi hỏi lại.

**Sau đó:**

1. Tôi chỉ sửa mục đó, cùng những mục buộc phải đổi theo, và cho bạn xem trước với sau.
2. Gói có mã mới, `7C91` hết hiệu lực.
3. Bạn duyệt một lần cho cả gói, không phải đọc lại phần không đổi.

**Đổi ý sau khi đã duyệt vẫn được, cho tới trước khi merge.** Khi đó tôi báo trước phần nào phải làm lại, bạn đồng ý rồi tôi mới làm. Đổi càng muộn thì càng phải làm lại nhiều, nên lúc này là rẻ nhất.

```text
aw · W-1                         stage: require  (2/8)
  Gói 7C91 vẫn đang chờ bạn: đổi một mục, hoặc aw-approve 7C91
```

> **Quan sát:** **Vướng 1.** Người chưa biết cách đổi một mục, vì khối lệnh chỉ có ví dụ đổi giả định.

---

### Lượt 10 · require · quyết

```text
› aw REQ-2 chi chap nhan so
```

```text
aw · đã ghi chỉ đạo cho W-1      stage: require  (2/8)
  Lời bạn   : "REQ-2 chi chap nhan so"
  Ảnh hưởng : phạm vi đã duyệt (1404) phải đổi theo một dòng
  Mã 7C91 hết hiệu lực
```

**Trước và sau**

| Mục | Trước | Sau |
|---|---|---|
| REQ-2 | Nhận `0…`, `+84…`, `84…`, có dấu cách, chấm, gạch | Chỉ nhận chữ số, viết dạng `0…` hoặc `84…` |
| REQ-6 (đổi theo) | Lý do "ký tự lạ" | Lý do "Chỉ nhập chữ số" |
| Phạm vi (đổi theo) | Có dòng nhận `+84` và dấu cách, chấm, gạch | Dòng đó thành "chỉ gồm chữ số" |

Ví dụ theo yêu cầu mới:

| Số nhập | Kết quả |
|---|---|
| `0912345679` | Đạt |
| `84912345679` | Đạt |
| `0912 345 679` | Không đạt: Chỉ nhập chữ số |
| `+84912345679` | Không đạt: Chỉ nhập chữ số |

**Tôi lưu ý một lần:** số chép từ danh bạ hay tin nhắn thường có dấu cách hoặc `+84`, nên người dùng sẽ phải tự xoá trước khi kiểm. Nếu bạn vẫn muốn vậy thì cứ duyệt.

Các mục còn lại không đổi. Mã dưới đây duyệt một lần cho cả phạm vi mới, yêu cầu và mức rủi ro thường.

```text
  aw-approve D25F       duyệt, tôi sang thiết kế
  aw <mã> <điều đổi>    đổi tiếp một mục
  aw-reject <lý do>     chưa đúng, tôi viết lại
```

> **Quan sát:** Đổi một yêu cầu kéo theo phạm vi đã duyệt. Agent nói ra dòng phải đổi theo và gộp cả hai vào một mã.

---

### Lượt 11 · require → design · quyết

```text
› aw-approve D25F
```

```text
aw · W-1 đã duyệt yêu cầu        stage: design  (3/8)
  Đã ghi: phạm vi mới, 7 yêu cầu, mức rủi ro thường
```

**Trang sẽ trông thế này**

```text
┌───────────────────────────────────────┐
│  Kiểm tra số điện thoại Việt Nam      │
│                                       │
│  [ 0912345678            ] [Kiểm tra] │
│                                       │
│  ✗ Không đạt                          │
│  Số đúng nhưng không kết thúc bằng 9  │
│  Di động · VinaPhone cấp số ban đầu   │
└───────────────────────────────────────┘
```

**Ba quyết định thiết kế**

| Mã | Tôi chọn | Đã loại |
|---|---|---|
| DEC-1 | HTML và JavaScript thuần, mở file là chạy | React, Vue: phải cài và build chỉ cho một ô nhập. Xử lý ở máy chủ: trái REQ-7 |
| DEC-2 | Tách luật (`kiem_tra.js`) khỏi giao diện (`index.html`) | Gộp một file: gọn hơn, nhưng test luật phải mở trình duyệt |
| DEC-3 | Kiểm theo thứ tự, dừng ở lỗi đầu tiên | Báo mọi lỗi cùng lúc: trái REQ-1, vốn chỉ cho một lý do |

**Thứ tự kiểm của DEC-3:** chưa nhập → có ký tự không phải số → đầu số không có → thiếu hoặc thừa số → không kết thúc bằng 9 → Đạt.

Số đúng nhưng không kết thúc bằng 9 vẫn hiện loại số và nhà mạng, như hình trên.

Sau khi bạn duyệt, tôi tự chia task, viết mã và chạy test. Tôi chỉ dừng lại khi có báo cáo rà, hoặc khi gặp điều chưa được duyệt.

```text
  aw-approve A351       duyệt cả thiết kế, tôi làm tới báo cáo rà
  aw <mã> <điều đổi>    đổi một mục, ví dụ: aw DEC-2 gộp một file
  aw-reject <lý do>     chưa đúng, tôi viết lại
```

---

### Lượt 12 · design · xem

```text
› aw-approve
```

```text
aw-approve · thứ đang chờ bạn    W-1, stage: design  (3/8)

  Thiết kế, mã A351 (chưa đổi từ lúc bạn xem)
    DEC-1  HTML và JavaScript thuần, mở file là chạy
    DEC-2  Tách luật khỏi giao diện
    DEC-3  Kiểm theo thứ tự, dừng ở lỗi đầu tiên

  Chưa ghi duyệt. Để duyệt cả gói:

  aw-approve A351
```

Lệnh không kèm mã chỉ để xem, nên tôi chưa coi đây là lời duyệt.

Demo vừa lộ ra một chỗ thừa: bạn mới xem xong, chỉ có một thứ đang chờ, mà vẫn phải gõ thêm mã. Nếu bạn muốn bỏ bước này, gõ:

`aw-rule aw-approve không kèm mã là duyệt, khi chỉ có một thứ đang chờ và nội dung chưa đổi`

Luật này áp dụng được ngay cho thiết kế đang chờ. Riêng merge tôi đề xuất vẫn phải kèm mã, vì merge khó quay lại.

> **Quan sát:** **Vướng 3.** Chỉ có một thứ đang chờ và vừa hiện xong, vậy mà lệnh không kèm mã lại thành một lượt thừa.

---

### Lượt 13 · design · hỏi

```text
› da ghi ra file nao chua
```

Rồi, nhưng mới chỉ có tài liệu, **chưa có dòng mã nào**. Tất cả nằm trong `~/github/kiem_tra_sdt/docs/aw/W1/`:

| File | Nội dung | Trạng thái |
|---|---|---|
| `pham_vi.md` | Phạm vi | bạn đã duyệt, đã commit |
| `yeu_cau.md` | 7 yêu cầu, 4 giả định, bảng đầu số | bạn đã duyệt, đã commit |
| `nhat_ky.md` | Từng quyết định của bạn, kèm nguyên văn | đã commit |
| `thiet_ke.md` | Thiết kế, mã `A351` | bản nháp, chưa commit, chờ bạn duyệt |

Các commit nằm trên nhánh việc `aw/W1`. Nhánh `main` mới có một commit rỗng, và chưa có gì được đẩy lên mạng.

`index.html`, `kiem_tra.js` và các file test chỉ được viết sau khi bạn duyệt thiết kế.

```text
aw · W-1                         stage: design  (3/8)
  Chờ bạn : aw-approve A351
```

> **Quan sát:** **Vướng 4.** Người phải tự hỏi mới biết file nào đã ghi, nằm ở đâu.

---

### Lượt 14 · design → verify · quyết

```text
› aw-approve A351
```

Đã ghi duyệt thiết kế. Từ đây tôi tự làm tới báo cáo rà: chia task, viết test trước rồi mới viết mã.

Test đỏ đúng như mong đợi vì chưa có mã. Giờ viết luật và trang.

```text
aw · W-1 đã viết xong mã         stage: verify  (6/8)
  Chia 2 task, làm xong cả 2, không gặp điều gì ngoài phần bạn đã duyệt
  Phán quyết : nên merge
```

**Mở trang để tự thử** (gõ nguyên dòng này trong phiên; tôi chưa chạy thử lệnh mở):

`! explorer.exe "$(wslpath -w ~/github/kiem_tra_sdt/index.html)"`

**Kết quả rà**

| Yêu cầu | Kết quả | Kiểm bằng gì |
|---|---|---|
| REQ-1 | đạt | Gõ và bấm nút thật trong Chrome |
| REQ-2 | đạt | Dấu cách, chấm, gạch, `+`, chữ cái đều bị từ chối |
| REQ-3 | đạt | Bảng đầu số trong mã khớp bảng bạn đã duyệt |
| REQ-4 | đạt | Đủ 63 mã vùng, khớp nguồn |
| REQ-5 | đạt | Thử đủ 9 chữ số cuối khác 9 |
| REQ-6 | đạt | 14 kiểu nhập sai |
| REQ-7 | đạt | Ngắt mạng vẫn chạy, không gửi gì ra ngoài |

Mọi test đều đạt. Tôi cũng cố tình làm hỏng luật theo 8 kiểu, và test bắt được cả 8.

**Hai phát hiện nhỏ, không chặn merge**

| Mã | Phát hiện | Tôi đề xuất |
|---|---|---|
| F-1 | Quên số 0 đầu, như `912345679`, thì báo "Đầu số 912 không có": đúng luật nhưng khó hiểu | Sửa thành "Thiếu số 0 ở đầu" |
| F-2 | Số cố định chỉ kiểm mã vùng và độ dài, nên `02400000009` vẫn Đạt | Bỏ qua, vì chưa có nguồn chắc chắn để kiểm sâu hơn |

**Bạn nên biết:** tôi vừa viết mã vừa rà, nên đây chưa phải rà độc lập như quy trình đòi. Bạn có thể yêu cầu một agent khác rà lại.

```text
  aw-approve AE8E       chấp nhận kết quả, bỏ qua F-1 và F-2, sang merge
  aw F-1 sửa            sửa F-1 trước, rồi tôi trình lại
  aw rà độc lập         cho agent khác rà trước khi bạn quyết
  aw-reject <lý do>     chưa đạt
```

> **Quan sát:** Agent tự làm liền `breakdown`, `implement`, `verify`, không hỏi gì. Người không thấy tiến độ ngoài hai dòng ngắn.

---

### Lượt 15 · verify · hỏi

```text
› Nguoi dung co the tu kiem chung lai o buoc nay khong?
```

Được. Tôi chạy thử trước các lệnh sẽ đưa cho bạn, để chắc là chúng dùng được.

Có, và đây là lúc nên làm nhất: mã đã xong nhưng chưa merge, nên thấy sai thì sửa vẫn rẻ. Bạn chọn một trong ba cách, hoặc làm cả ba.

**1. Tự thử trên trang.** Dán địa chỉ này vào trình duyệt trên Windows:

`\\wsl.localhost\Ubuntu-24.04\home\…\github\kiem_tra_sdt\index.html`

| Nhập | Phải thấy |
|---|---|
| `0912345679` | Đạt, VinaPhone |
| `84912345679` | Đạt, VinaPhone |
| `0912345678` | Không đạt: Số đúng nhưng không kết thúc bằng 9 |
| `0912 345 679` | Không đạt: Chỉ nhập chữ số |
| `091234` | Không đạt: Thiếu 4 chữ số |
| `0123456789` | Không đạt: Đầu số 012 không có |
| `02438251239` | Đạt, Cố định |

Nên thử thêm số thật của bạn và người quen. Bảng trên do tôi chọn nên có thể sót đúng chỗ tôi không nghĩ tới.

**2. Tự chạy lại test.** Gõ trong phiên này, phải thấy `pass 14` và `fail 0`:

`! node --test ~/github/kiem_tra_sdt/*.test.js`

**3. Tự đọc mã.** Toàn bộ luật nằm trong một file 63 dòng: `~/github/kiem_tra_sdt/kiem_tra.js`

**Thử xong thì:**

| Kết quả | Bạn gõ |
|---|---|
| Đúng ý | `aw-approve AE8E` |
| Có chỗ sai | `aw nhập … thì ra …, phải là …` |
| Đúng yêu cầu nhưng bạn đổi ý | `aw REQ-n <điều muốn đổi>` |

```text
aw · W-1                         stage: verify  (6/8)
  Chờ bạn thử, không giới hạn thời gian. AE8E vẫn còn hiệu lực
```

> **Quan sát:** **Vướng 4.** Báo cáo không nói cách tự kiểm, người phải hỏi.

---

### Lượt 16 · verify → deploy · quyết

```text
› aw-approve AE8E
```

```text
aw · W-1 đã duyệt báo cáo rà     stage: deploy  (7/8)
  Đã ghi: chấp nhận kết quả, bỏ qua F-1 và F-2
```

**Chờ bạn quyết: merge vào `main`**

| Mục | Nội dung |
|---|---|
| Merge | Nhánh `aw/W1` vào `main` của `kiem_tra_sdt`, chỉ trên máy bạn |
| Điều kiện | Mã không đổi từ lúc rà; `main` chưa có gì mới; 14 test đạt |
| Phát hành | Không, vì chưa có nơi phát hành; trang mở trực tiếp từ file |
| Đường lui | Một lệnh `git revert`, không có dữ liệu nào phải khôi phục |

Repo chưa có remote, nên merge xong vẫn chưa có gì được đẩy lên mạng.

Đây là bước không uỷ quyền được: tôi chỉ merge khi có mã này từ bạn.

```text
  aw-approve 18EC       merge, không phát hành, xong việc
  aw phát hành ở …      nếu bạn muốn đưa trang lên mạng
  aw F-1 sửa            đổi ý vẫn kịp; tôi sẽ sửa, rà và trình lại
  aw-reject <lý do>     chưa merge
```

> **Quan sát:** `aw-approve AE8E` cũng bỏ qua F-1 và F-2, đúng như dòng lệnh đã ghi.

---

### Lượt 17 · deploy → xong · quyết

```text
› aw-approve 18EC
```

```text
aw · W-1 xong                    8/8
  Đã merge vào main (bc3e30e), 14 test đạt trên main
  operate: bỏ qua, vì không phát hành
  Hoàn tác: git revert -m 1 bc3e30e
```

Trang nằm ở `~/github/kiem_tra_sdt/index.html`, chỉ có trên máy bạn. Nhánh `aw/W1` tôi vẫn giữ.

> **Quan sát:** Merge luôn cần mã. Phần nhận xét sau buổi demo nằm ở mục 4.

---
## 4. Rút ra điều gì

| # | Vướng | Lượt | Sửa engine thế nào | Trạng thái |
|---|---|---|---|---|
| 1 | Tưởng phải duyệt từng mục; không biết cách đổi một mục | 8, 9 | Đầu gói ghi “một mã duyệt cả gói”; khối lệnh luôn có ví dụ đổi một mục có thật trong gói | người đã chốt (D-211) |
| 2 | Không hiểu mã | 5 | Giải thích mã ở lần dùng đầu tiên | người đã chốt (D-211) |
| 3 | `aw-approve` không kèm mã thành lượt thừa | 12 | Duyệt luôn khi chỉ có một thứ đang chờ và vừa hiện xong; merge vẫn cần mã | người đã chốt (D-211) |
| 4 | Phải hỏi file ở đâu, tự kiểm thế nào | 13, 15 | Mỗi lần dừng đều nêu file ở đâu và cách tự kiểm | người đã chốt (D-211) |
| 5 | Tưởng agent phỏng vấn trước khi viết; agent lại tự điền giả định | 7 | Hỏi trước những điều chỉ người biết, rồi mới viết yêu cầu | **chờ người chọn** (spec SP10 §7) |

Vướng 5 không có trong phần tổng kết lúc cuối buổi: agent bỏ sót, và chỉ thấy khi dựng bản ghi này. Đó là lý do quy trình đòi đọc lại
bản ghi trước khi chốt.

**Chạy tốt:** đổi ý ba lần mà chỉ đúng phần liên quan phải làm lại; mã cũ mất hiệu lực đúng lúc; agent không hỏi gì trong lúc chia task và
viết mã.

**Buổi này chưa chứng minh được:** `aw-rule` (chưa dùng lần nào, dù là phần cốt lõi); agent không tự duyệt được; rà độc lập.

**Chưa phỏng vấn:** cuối buổi agent tự tổng kết chứ chưa hỏi các câu ở mục 5 của quy trình. Phần trên vì thế là quan sát của agent, chỉ bốn
điểm đầu được người xác nhận.
