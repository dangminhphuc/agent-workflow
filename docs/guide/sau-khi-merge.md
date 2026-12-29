# Sau khi báo cáo rà được duyệt: `deploy`, `operate`, `aw sync`

Trang này dành cho người dùng `aw` trong repo của mình, nối trang [Cài đặt](cai-dat-va-loi.md) và trang
[Dùng với Claude Code](claude-code.md). Sau `verify` một việc còn hai stage: `deploy` (người quyết có phát hành hay
không, rồi merge) và `operate` (theo dõi bản phát hành). Engine không merge và không phát hành hộ: nó kiểm điều kiện,
ghi kết quả, và in bước kế.

Mọi lệnh dưới đây chạy trong worktree của việc, dưới dạng `python3 aw/aw.py <lệnh>`. `python3 aw/aw.py next` luôn in
đúng những gì còn chờ; trang này giải nghĩa phần in ra. Khi chữ trong trang và chữ engine in khác nhau, tin engine.

Trước đó, ở cổng `verify`, `aw next` liệt kê các lệnh chờ bạn (`aw set FIND-<n> Choice fix` hay `skip` cho mỗi phát hiện,
`aw accept`, `aw approve review-report`). Với Claude Code, `/aw-approvals` in cả các dòng sẽ được hỏi, theo thứ tự.

## 1. `deploy`: quyết phát hành rồi merge

1. Agent soạn `delivery.md`: `- Release: none` (để trống cho bạn), `- Environment` (nơi phát hành, nếu có), và
   `## Rollback` (cách hoàn tác bản phát hành), rồi lưu.
2. Bạn quyết có phát hành không. Chưa quyết thì `aw next` in: người quyết có phát hành không: chưa đặt `Release`,
   kèm lệnh `aw set head Release yes|"no: <lý do>"`.

   | Bạn muốn | Gõ |
   |---|---|
   | Phát hành | `python3 aw/aw.py set head Release yes` |
   | Không phát hành | `python3 aw/aw.py set head Release "no: <lý do>"` |

   Với `yes`, lời khai ở nhánh đích phải có lệnh `release` ở stage `deploy` và `signals` ở stage `operate`; thiếu lệnh
   nào thì engine nói và cổng không mở.
3. Bạn đọc đường lui rồi xác nhận: `python3 aw/aw.py confirm rollback`. Lệnh chốt `Release` và `## Rollback` như chúng
   đang viết; đổi một trong hai sau đó thì phải xác nhận lại. Chưa xác nhận thì `aw next` in: người xác nhận đường lui
   của bản phát hành trước khi merge (với `Release: no`: người xác nhận “không phát hành” và `## Rollback` trước khi
   merge).
4. Máy kiểm trước khi merge: phiên bản thay đổi trùng bản đã rà, báo cáo được duyệt và phán `merge`, nhánh đích chưa đi
   tiếp, góp ý PR (nếu có) đã được quyết. Mọi điều kiện đạt thì `aw next` in:

   ```text
   mọi điều kiện đã đạt: người merge bằng cách của bạn (git hay GitHub), đẩy lên `main`, rồi nhắn “tiếp”.
   ```

   (`main` là nhánh đích của bạn.) Sau câu này engine còn in “lần fetch cuối …” và “file chưa khớp bản đã rà …”: đó chỉ
   là so sánh với nhánh đích chưa merge, tự hết sau khi merge. Điều kiện nào chưa đạt thì `aw next` nói điều kiện đó
   thay cho câu trên.
5. Bạn merge và đẩy lên nhánh đích, bằng cách của bạn. Không sửa gì giữa lúc báo cáo được duyệt và lúc merge: sửa thì
   bản sắp merge không còn là bản đã rà, engine báo và việc phải rà lại.
6. `aw next`: máy nhận ra merge (merge ff, merge commit, hay khớp nội dung) và ghi `delivery-result.md` lên nhánh
   `aw-records` (`Merge commit`, `Merged by`, `Detected`, …). Nếu bản đã merge khác bản đã rà, engine không quay lại
   sửa: nó dừng và bảo mở việc mới, trỏ về việc này.

Với `Release: no`, việc xong ngay sau bước 6: `aw next` in “mọi stage đã xong”, kèm phần còn lại cho bạn. Cả hai đều làm ở checkout chính, lúc nào
cũng được:

- `git pull` ở nhánh đích, khi checkout của bạn chưa có thay đổi vừa merge;
- `git worktree remove <worktree của việc>`, sau khi đóng phiên đang mở ở đó. Nhánh `aw/<tên>` và hồ sơ của việc vẫn còn. Git từ chối khi
  trong worktree còn file chưa commit; xem các file đó trước khi quyết.

## 2. Có phát hành (`Release: yes`)

Sau merge, mỗi lần `aw next` máy hỏi lệnh `release` của lời khai:

| Tình trạng | `aw next` in | Bạn làm |
|---|---|---|
| Chưa có kết quả | đã merge, chưa có kết quả phát hành: người phát hành (hay chờ hệ thống triển khai) rồi nhắn “tiếp” | phát hành bằng hệ thống của bạn, rồi bảo agent “tiếp” |
| Bản phát hành không đạt | bản phát hành `<phiên bản>` không đạt: người hoàn tác hoặc phát hành lại ở hệ thống triển khai, rồi nhắn “tiếp” | hoàn tác theo đường lui đã ghi, hoặc phát hành lại |
| Lệnh `release` không hỏi được | không lấy được kết quả phát hành; làm theo lời trên rồi nhắn “tiếp” | đọc nguyên nhân in phía trên, sửa rồi “tiếp” |
| Đạt, hoặc đã hoàn tác | máy ghi `Released version`, `Released commit`, `Released at` (hoặc `Rolled back`) vào `delivery-result.md` và sang `operate` | — |

`aw` không biết phát hành là gì. Lệnh `release` của repo trả báo cáo `aw-release/1` (hợp đồng ở
`docs/specs/SP6a-release.md` §4.3), và bản được phát hành phải chứa commit đã merge. Máy không bao giờ tự phát hành
hay tự hoàn tác. Khi bạn hoàn tác ở hệ thống của mình, lệnh `release` phải báo `rolled-back` (ví dụ: bản phát hành
bị đánh dấu pre-release, hay bị gỡ).

## 3. `operate`: theo dõi bản phát hành

1. Agent lưu `operational-feedback.md` (ban đầu chỉ có `- Window: none`); chưa có thì `aw next` nói: chưa có
   `operational-feedback`.
2. Bạn đặt độ dài khoảng theo dõi, tính từ lúc phát hành. Chưa đặt thì `aw next` in:
   người đặt độ dài khoảng theo dõi (`7d`, `12h`) rồi nhắn “tiếp”, kèm lệnh `aw set head Window <n>d`.

   | Gõ | Ý nghĩa |
   |---|---|
   | `python3 aw/aw.py set head Window 7d` | 7 ngày |
   | `python3 aw/aw.py set head Window 12h` | 12 giờ |

3. Trong khoảng, mỗi lần `aw next` máy chạy lệnh `signals` của lời khai và giữ lại tín hiệu chưa thấy. Có tín hiệu
   mới thì `aw next` giao agent đọc (engine nói: `operational-feedback` không dựng từ phiên bản hiện tại của
   `signals`; xét lại theo bản mới rồi lưu): agent đối chiếu với tiêu chí của các yêu cầu, ghi một mục `OPS-<n>` cho
   mọi điều bất thường, và một phiên chấm độc lập kiểm xem có bỏ sót điều nào không.
4. Bạn quyết từng mục, ngay khi mục xuất hiện, không đợi hết khoảng:

   | Quyết định | Gõ |
   |---|---|
   | Thành việc mới | `python3 aw/aw.py set OPS-1 Decision new-work` |
   | Không cần, kèm lý do | `python3 aw/aw.py set OPS-1 Decision "dismiss: <lý do>"` |

   Còn mục chờ thì `aw next` in “chờ người duyệt: aw set OPS-1 Decision new-work|"dismiss: <lý do>"”. Mục là sự cố
   đang chạy thì bạn còn quyết hoàn tác
   (`python3 aw/aw.py set OPS-1 Rollback yes`, hay `no`): quyết `yes` thì khoảng kết thúc ngay và mục thành việc mới.
5. Còn trong khoảng, `aw next` in “còn theo dõi tới `<giờ>`; gọi `aw next` sau để lấy tín hiệu mới”. Engine không có
   tiến trình nền: gọi `aw next` định kỳ (cron, hay `/loop` của Claude Code) thì mới có tín hiệu mới.
6. Hết khoảng, `aw next` nhìn lần cuối rồi chốt. Mọi mục đã có quyết định thì `aw next` in “mọi stage đã xong”.
   Ngoại lệ: hệ thống giám sát chưa báo tín hiệu nào trong suốt khoảng thì việc **chưa** xong — engine không tự kết
   luận “không có sự cố” khi chưa thấy tín hiệu nào. Nó in: hết khoảng theo dõi mà hệ thống giám sát chưa báo tín hiệu
   nào; người xem lệnh `signals` của lời khai rồi nhắn “tiếp”. Bạn chạy thử lệnh `signals` của lời khai: lỗi thì sửa
   lệnh (đổi lời khai, duyệt lại ở nhánh đích); chạy đúng mà chưa có gì mới thì đặt lại `Window` dài hơn để máy tiếp tục
   lấy tín hiệu, rồi gọi `aw next`.

Mục quyết `new-work` là nguồn của việc mới: `python3 aw/aw.py start <tên> --target main --ops <việc-cũ>:OPS-1`.
Lệnh `signals` (hai mẫu có sẵn, và quy ước viết một lệnh) ở trang [Lệnh `signals`](signals.md).

## 4. Khi nhánh đích đi tiếp

**Việc chưa merge.** Nhánh đích nhận commit khác trong khi việc còn mở thì `aw next` dừng và bảo chạy `aw sync`
(ở `verify`: “nhánh đích `main` đã đi tiếp: chạy `aw sync` rồi `aw next`, chưa mở lượt rà”; ở `deploy`:
“nhánh đích `main` đã đi tiếp: chạy `aw sync`”). Sau `aw sync`, điểm xuất phát của việc là đầu nhánh đích mới.
Có hai đường, và lời in ra của `aw sync` nói việc đi đường nào:

- **Commit mới không đụng gì mà việc dựa vào:** máy tự dời điểm xuất phát và giữ dấu duyệt của work item. Phán chấm đạt
  được giữ khi đoạn nó trỏ tới không đổi. Vẫn làm lại: test ở điểm xuất phát mới và trên bản đã ghép, lượt rà, e2e, lưu
  lại `delivery.md`, và bạn duyệt báo cáo rà. Gói duyệt báo cáo ghi máy đã dời từ đâu tới đâu, giữ phán nào.
- **Có xung đột, hay commit mới đụng** lời khai của repo (kể cả dòng `Engine`), file hàng rào, tài liệu lời khai giao cho
  stage, tài liệu tri thức về mã của việc, file của thay đổi, phần mã của một task, hay mã hiện có mà thiết kế nêu: agent
  đặt lại `Base`, rồi các stage chấm lại từ `plan` (duyệt lại, lưu lại artifact, lượt rà mới, chạy e2e). Dòng
  “máy không tự dời được điểm xuất phát vì” nói lý do. Tránh bằng cách gộp các việc đang mở trước, rồi mới đẩy thứ khác
  lên nhánh đích.

**Việc đã merge.** Thay đổi của lượt rà đã duyệt đã nằm trên nhánh đích thì `deploy` và `operate` chạy tiếp, kể cả khi
nhánh đích vừa đổi dòng `Engine` (ghim bản engine mới). `aw next` không đòi `aw sync`; nó in một dòng dưới
“Báo sớm (chưa chặn)”, ví dụ:

```text
cổng lời khai đóng vì `aw/repo.md` ở điểm xuất phát khai engine 2.0.0.dev8, khác bản đang chạy 2.0.0.dev9; thay đổi của việc đã nằm trên nhánh đích (merge 54847354bd77, nhận ra bằng `fast-forward`), nên máy chỉ chạy `deploy` và `operate` bằng lời khai đã duyệt ở điểm xuất phát, không chạy lại stage nào trước đó
```

(engine in hai phiên bản và mã commit merge của việc bạn). Điều kiện: mọi phần của lời khai ở điểm xuất phát đã được duyệt.
Lời khai ở điểm xuất phát còn phần chưa duyệt, hoặc việc chưa merge mà engine khác phiên bản với lời khai, thì cổng vẫn
đứng: `aw next` in “khai engine phiên bản khác phiên bản đang chạy”, “chạy đúng bản đã khai hoặc sửa mục `Engine`”, và
“Người duyệt chạy `aw approve declaration` (trên nhánh đích) rồi merge”.

## 5. Engine nào đang chạy

- `python3 aw/aw.py`: luôn là đúng bản ghi ở dòng `Engine` trong `aw/repo.md` của repo nơi bạn chạy lệnh. Trong
  worktree của một việc, đó là dòng `Engine` của nhánh việc; nhánh đích ghim bản mới thì chỉ việc bắt đầu từ điểm xuất
  phát mới mới dùng bản mới.
- `python -m aw` từ một bản cài mã nguồn (`pip install -e`): engine là mã của checkout đó, dù bạn đứng ở worktree nào.
  Checkout đó đi tới bản mới hơn dòng `Engine` ở điểm xuất phát của việc thì: việc đã merge đi tiếp (mục 4), việc chưa
  merge dừng ở cổng lời khai của `plan`.

## Lỗi thường gặp

Mỗi dòng ở cột trái là chữ engine in ở `aw next`; cột phải là việc cần làm.

| Engine in | Việc cần làm |
|---|---|
| người quyết có phát hành không: chưa đặt `Release` | `aw set head Release …` (mục 1) |
| người xác nhận đường lui của bản phát hành trước khi merge | `aw confirm rollback`, sau khi đọc `delivery.md` (mục 1) |
| nhánh đích `main` đã đi tiếp: chạy `aw sync` | mục 4 |
| đã thấy merge nhưng chưa ghi được lên `aw-records`; xem lời trên rồi nhắn “tiếp” | máy không đẩy được nhánh `aw-records`: mạng, hay quyền đẩy |
| không lấy được kết quả phát hành; làm theo lời trên rồi nhắn “tiếp” | lệnh `release` không hỏi được (mục 2) |
| người đặt độ dài khoảng theo dõi (`7d`, `12h`) rồi nhắn “tiếp” | `aw set head Window …` (mục 3) |
| không lấy được tín hiệu; làm theo lời trên rồi nhắn “tiếp” | lệnh `signals` lỗi: sửa kết nối hay đăng nhập, rồi “tiếp” |
| hết khoảng theo dõi mà hệ thống giám sát chưa báo tín hiệu nào; người xem lệnh `signals` của lời khai rồi nhắn “tiếp” | chưa có tín hiệu nào nên việc chưa xong: xem mục 3, bước 6 |
| aw/repo.md khai engine phiên bản khác phiên bản đang chạy | chạy đúng bản đã ghi ở dòng `Engine`, hoặc sửa mục `Engine` rồi duyệt ở nhánh đích (mục 4, 5) |
