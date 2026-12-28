# SP10a Task 8 — phiên thật trên engine, agent gõ thay người (2026-12-27)

Làm theo `docs/trial/QUY-TRINH-demo-phong-van.md`, engine thật. Đây **không** phải buổi “người gõ”: người bảo agent
“tự làm việc thay người”, nên mọi lệnh `(chỉ người)` và mọi `/aw*` trong phiên do agent gõ qua PTY. Dấu duyệt mang
`via: claude` và tên git của máy, không chứng minh người đã ngồi gõ. SP10a vì thế chưa đóng (plan Task 8, D-215).

Màn hình chép từ bản ghi PTY của phiên Claude Code, chỉ rút đường dẫn nhà. Bản ghi đầy đủ nằm ngoài repo.

## 1. Buổi này là gì

| | |
|---|---|
| Thử điều gì | Bốn lệnh SP10a trên engine thật, việc đi hết 8 stage; P1–P4 của spec §9 |
| Việc | “Hiện tên tỉnh thành khi người dùng gõ số điện thoại cố định.” Repo thử `kiem_tra_sdt_sp10a`, việc `2026-12-27-ten-tinh-hien` |
| Người | không ngồi ở bàn phím; agent đóng vai người theo lời uỷ quyền trong phiên Cursor |
| Agent | Claude Code 2.1.358, Sonnet, phiên tương tác `--ax-screen-reader` |
| Thật | engine `.pyz` sha256 `873a369af0bf95e4da55461645bb134c709f41dffe387e2764e0d1648675968d`; hook; 43 dấu trong `approvals.json`, tất cả `via: claude`; merge fast-forward `main` `2d21a64..77db54b`; `aw-records` `b916a8b` đẩy lên `origin` giả (bare local) |
| Không thật | người không gõ; lời khai duyệt ở terminal bằng PTY; `aw reopen breakdown` và một số `aw continue` gõ ở terminal; merge làm bằng `git merge --ff-only` vì SP10d chưa có; phỏng vấn cuối buổi không làm được |

Hai bản sửa engine chưa commit trên nhánh `docs/sp10-nguoi-quan-ly`, đã nằm trong `.pyz` trên: gói `plan` chỉ đường nguồn đã lưu và liệt kê loại việc; `runner` tạo thư mục báo cáo khi checkout Base chưa có `.aw/`.

## 2. Một việc đi qua mắt người dùng

| Stage | Người thấy | Người gõ (agent thay) | File |
|---|---|---|---|
| plan | gói `4D71`, điểm xuất phát, nguồn 1 tin cậy | `/aw <lời>`, `/aw-approve 4D71` | `work-item.md`, `sources/1.md` |
| require | Q-1 in trọn; gói `525D` rồi `F158` sau khi sửa Q-2 | `/aw Q-1 giữ`, `/aw-approve`, sau đó `/aw Q-2 <câu đúng>` | `requirements.md`, `open-questions.md` |
| design | gói `CED5` rồi `F4C1` sau Q-3 | `/aw-approve`, `/aw Q-3 giữ` | `design.md` |
| breakdown, implement | Proof văn xuôi bị chặn; INV-006 vì `test:test.py::…` | terminal `aw reopen breakdown`; lời nhắc agent sửa Proof và Tests | `task-plan.md`, `change.md`, mã, test |
| verify | 6 lượt rà; FIND-12 sai ba lần; gói `5C00`, `E3DA`, `969C` | `/aw-reject` ba lần, `/aw-approve` | `review/1.md` … `review/6.md` |
| deploy | gói `8433`; chờ merge; chờ `origin` | `/aw-approve 8433`, merge git, thêm `origin`, `/aw tiếp` | `delivery.md` |
| operate | bỏ qua vì `Release: no` | không gõ | — |

**Số đo:** từ `aw start` 05:58 UTC tới `done` 10:11 UTC, khoảng 4 giờ 13 phút, gồm nhiều vòng rà và hai lần dựng lại phiên. 43 dấu người, tất cả `via: claude`: 8 `approve`, 4 `confirm`, 3 `reject`, 28 `set`. Không đếm được lượt hỏi/xem của người thật vì không có người ngồi gõ.

Kết quả engine: `aw next` → `step: done`, `stage: operate`, “mọi stage đã xong”.

## 3. Màn hình chính (nguyên văn, rút gọn)

### Giao việc

```text
you: /aw Hiện tên tỉnh thành khi người dùng gõ số điện thoại cố định.
UserPromptExpansion says: aw · đã ghi lời bạn thành nguồn 1, đúng từng chữ.
```

### Plan, gói `4D71`

```text
aw · 2026-12-27-ten-tinh-hien   stage: plan (1/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phạm vi       loại việc: feature; nhánh đích: main
                điểm xuất phát: 2d21a64 “aw: duyệt lời khai”
                nguồn 1: lời bạn (tin cậy)
                  “Hiện tên tỉnh thành khi người dùng gõ số điện thoại cố định.”

ĐỌC Ở ĐÂU
  docs/aw/2026-12-27-ten-tinh-hien/work-item.md

TỰ KIỂM
  ! git show 2c403e0

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw-reject <lý do>            chưa đúng, làm lại

Mã 4D71 là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.
```

```text
you: /aw-approve 4D71
UserPromptExpansion says: aw · đã duyệt gói 4D71
```

> **Quan sát:** P1 trên phiên tương tác: hook nhận lệnh, chữ engine hiện, agent chạy tiếp. P2 sau D-221: gói plan có điểm xuất phát và nguồn, không cắt.

### Require, Q-1 in trọn

```text
aw · 2026-12-27-ten-tinh-hien   stage: require (2/8)

CẦN LỜI CỦA BẠN
  Q-1           Sau sáp nhập, các mã vùng của tỉnh cũ vẫn chạy song song. Với
một mã như `0204` (Bắc Giang cũ, nay
                thuộc Bắc Ninh), trang nên hiện tên nào: tên mới kèm tên cũ, chỉ
 tên mới, hay chỉ tên cũ?
                tạm giả định: hiện tên tỉnh thành hiện hành sau sáp nhập, kèm
"(trước đây: tên cũ)" khi tỉnh cũ của
                mã vùng mang tên khác.
                đúng như giả định thì gõ: /aw Q-1 giữ

ĐỌC Ở ĐÂU
  docs/aw/2026-12-27-ten-tinh-hien/open-questions.md

GÕ TIẾP
  /aw Q-1 <trả lời>             trả lời một mục
```

> **Quan sát:** câu hỏi không còn bị cắt như buổi 2026-12-26. Lý do rủi ro trên gói `525D` vẫn cắt một dòng (`không đăng nhập, k…`), đúng chỗ D-221 để lại.

### Deploy, gói `8433`, rồi chờ merge

```text
aw · 2026-12-27-ten-tinh-hien   stage: deploy (7/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phát hành     không phát hành: repo không khai lệnh phát hành
  đường lui     Không phát hành: lời khai của repo không ghi lệnh phát hành hay
hệ thống triển khai nào; trang là
                file tĩnh trong repo. Việc này dừng ở merge. …

GÕ TIẾP
  /aw-approve 8433              duyệt cả gói này
  /aw-reject <lý do>            chưa đúng, làm lại

Mã 8433
```

```text
CẦN BẠN LÀM
  mọi điều kiện đã đạt: người merge bằng cách của bạn (git hay GitHub), đẩy lên
`main`, rồi gõ `/aw tiếp`.
```

Sau merge local, engine báo `repo không có remote origin`. Thêm bare local làm `origin`, đẩy `main`, `/aw tiếp`:

```text
step: done
work: 2026-12-27-ten-tinh-hien
stage: operate
```

```text
claude: Engine báo việc 2026-12-27-ten-tinh-hien đã xong: mọi stage đã hoàn tất.
```

## 4. P1–P4

| # | Kết quả buổi này |
|---|---|
| P1 | Đạt trên phiên tương tác (hook, chữ hiện, agent chạy tiếp). Người gõ là agent qua PTY, nên **chưa** đủ tiêu chí “người gõ” để đóng SP10a. P1 không hỏng, không mở lại D-211. |
| P2 | Gói hiện khi agent dừng, đọc được hơn buổi 2026-12-26: plan có điểm xuất phát; Q-1 in trọn; design nêu phương án không chọn. Còn cắt: lý do rủi ro một dòng; một số dòng tiêu chí trong gói rà. |
| P3 | Chưa thử đúng câu spec (phiên mở ở checkout chính rồi vào worktree). Quan sát: checkout chính chỉ có `/aw-start`; gõ `/aw` thì Claude báo `Unknown command: /aw`. Phiên mở sẵn trong worktree thì hook chạy. SP10d chưa lấy được kết luận “làm tiếp trong cùng phiên từ checkout chính”. |
| P4 | Claude xếp lệnh khi agent đang làm: `Queued · ctrl+x ctrl+s to send now`. Hook chạy sau hết lượt, không chạy ngay. Lần thử đầu trên việc `hien-ten-tinh`, `/aw` xếp hàng bị dính vào nguồn 1. Dừng gấp thì bấm Esc trước. |

## 5. Rút ra điều gì

Vướng W-1 trên việc này:

| # | Vướng W-1 | Xuất hiện lại? |
|---|---|---|
| 1 | Tưởng phải duyệt từng mục; không biết đổi một mục | Không trên các gói đã chép: đầu gói “một mã duyệt cả gói”, khối lệnh có ví dụ `/aw REQ-1` / `/aw DEC-1` / `/aw FIND-23`. |
| 2 | Không hiểu mã | Không trên gói plan: có câu giải thích mã. |
| 3 | `aw-approve` không mã thành lượt thừa | Không đo được với người thật. Agent luôn gõ kèm mã. |
| 4 | Phải hỏi file ở đâu, tự kiểm thế nào | Không trên các gói đã chép: có `ĐỌC Ở ĐÂU` và `TỰ KIỂM`. |
| 5 | Phỏng vấn trước khi viết yêu cầu | Q-1 được hỏi ở require, đúng engine. Phỏng vấn tối đa 3 câu của SP10b chưa có trong lát này. Agent vẫn tự đặt giả định Q-2, Q-3. |

Vướng mới, chờ người chọn:

| # | Vướng | Đề xuất |
|---|---|---|
| 6 | Gói `plan` lúc `/aw` đã lưu nguồn vẫn chỉ agent vào nháp `.aw/draft/.../sources/` | Đã sửa trên cây làm việc, chưa commit: gói liệt kê nguồn đã lưu, chữ nguồn, loại việc. |
| 7 | Test Base Node thoát 7 vì checkout sạch không có `.aw/` để ghi junit | Đã sửa trên cây làm việc, chưa commit: tạo thư mục báo cáo trước khi chạy. |
| 8 | INV-006 in ví dụ `test:test.py::…` cho test Node classname `test` | Sửa ví dụ lấy đúng đường file test. |
| 9 | `pointers.split_list` cắt tên test ở dấu phẩy | Không cắt trong tên `test:…::…`, hoặc bảo người đặt tên không dấu phẩy. |
| 10 | Lượt rà bỏ qua `evidence/test.json`, FIND-12 block sai ba lần; finding giữ từ lượt trước vẫn block | Lệnh rà phải đọc evidence; finding đã rút không còn chặn. |
| 11 | `/aw Q-2 giữ` chép giả định “chứa đủ một mã vùng”, lệch REQ-1 “bắt đầu bằng” | Hỏi lại khi giả định và yêu cầu lệch chữ; đừng để “giữ” khoá câu sai. |
| 12 | Việc kẹt khi repo không có `origin`: `aw sync` và ghi `aw-records` | Tài liệu repo thử phải có `origin`; hoặc engine nói rõ hơn ngay từ `aw start`. |
| 13 | Merge vẫn là bước git ngoài bốn lệnh | Đúng phạm vi: thuộc SP10d. |
| 14 | Checkout chính không có `/aw` | Cài lệnh vào checkout chính, hoặc giữ luật “mở phiên ở worktree” (đã ghi ở `/aw-start`). |

**Chạy tốt:** `/aw <lời>` thành nguồn; duyệt bằng mã; gói D-221 đọc được; việc đi `done`; `via: claude` trên mọi dấu.

**Chưa chứng minh:** người thật gõ Task 8; P3 đúng câu spec; Stop ≤ 1 giây (vẫn 1,73 s); bốn lệnh đủ từ giao việc tới merge mà không ra terminal.

**Chưa phỏng vấn:** không có người dùng ngồi cuối buổi.
