# SP4d1 — Engine: quét bảo mật đầy đủ và danh tiếng phụ thuộc

Trạng thái: **đã duyệt** (D-118). Quyết định nền: D-041, D-042, D-086 (E3, E4), D-097, D-116, và yêu cầu của người ngày 2026-12-07: **engine không phụ thuộc ngôn ngữ lập trình**. Luật: `interface/stages/04-implement.md` (`CAP-implement-05`, `06`, `08`, `09`–`11`, `13`, `14`), `interface/invariants.md`. Khung đã có: SP4b2 (`scan.py`, `evidence.py`, `exceptions.py`), SP4c1 (`sarif.py`, `machine_runs.py`).

## 1. Mục tiêu và vì sao

Hôm nay `implement` chạy thật nhóm `secret` và luật máy của repo. Nhóm `sast`, `sca`, `iac`, `container` và kiểm danh tiếng phụ thuộc báo “chưa làm, thuộc SP4d” và chặn; repo chỉ qua được bằng cách tắt chúng. Việc chạy qua `implement` vì thế chưa được quét thứ nào ngoài secret (cái giá của D-097).

**Xong lát này:** trên repo mẫu viết bằng ít nhất hai ngôn ngữ khác nhau, `aw next` ở `implement` chạy `sast`, `sca`, `iac`, `container`, nhóm khai thêm và kiểm danh tiếng; so với điểm xuất phát; chỉ chặn phát hiện mới từ mức đã khai; ngoại lệ đi qua cơ chế sẵn có (`CAP-implement-13`, `14`). Không dòng nào của engine nêu tên công cụ quét, registry hay ngôn ngữ.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- Engine chỉ định nghĩa **hợp đồng**: lệnh chạy, báo cáo SARIF cho phát hiện, JSON cho phụ thuộc và danh tiếng. So sánh, ngưỡng, chặn, ngoại lệ do engine làm trên dữ liệu trung tính.
- Công cụ cụ thể do **lời khai của repo** khai (SP3c §5.2). Mẫu khai (semgrep, osv-scanner, trivy, checkov…) nằm ở tài liệu và gợi ý của `aw init`, không nằm trong mã.
- `CAP-implement-05`, `06`, `08` hết “chưa làm”; `CAP-implement-09`–`11` và kiểm phiên bản thư viện không còn đọc riêng file của Python.

Không mục tiêu:
- Bao công cụ, tải công cụ, cài công cụ, quản lý dữ liệu lỗ hổng. Thiếu công cụ thì không đạt (E3).
- Gọi mạng từ engine. Mạng là việc của lệnh repo khai (bảng quyền mạng ở SP3b §5.9 chưa giữ; lát này không đổi).
- `dast` (đã ở `verify`, SP4c1); chữ ký (SP4d2); `operate` (SP4d3); wrapper và phát hành (SP4d4).
- Khai thêm mẫu tên file nhận ra IaC/container: giữ cách dò theo tên hiện có (`scan.py`), vốn đã trung tính.

Phản mục tiêu:
- Một nhóm không chạy được mà vẫn được coi là đạt.
- Mã engine có nhánh riêng cho một ngôn ngữ, công cụ hay registry.
- Giá trị secret nằm trong thông điệp của công cụ lọt vào bằng chứng hay terminal (`INV-015`).
- Công cụ sửa cây mã mà không bị phát hiện.

## 3. Ràng buộc
- Như SP4a §3: Python ≥ 3.9, chỉ thư viện chuẩn, `mypy --strict`, ba hệ điều hành. Lệnh chạy bằng danh sách tham số, không qua shell.
- Báo cáo và JSON của công cụ là dữ liệu không tin: chặn kích thước, loại ký tự, thông điệp giống secret thì ẩn (như `sarif._kept`).
- Giữ nguyên: so điểm xuất phát với thay đổi, chỉ phát hiện mới chặn (D-041 B), tắt tại chỗ (`CAP-implement-07`), ngoại lệ theo mục (`CAP-implement-14`).
- Lời khai cũ phải còn đọc được; lời khai không khai gì thêm thì nhóm bật mà thiếu lệnh bị chặn có chỉ dẫn (§5.2).

## 4. Phương án

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| Công cụ của nhóm | repo khai lệnh cho từng nhóm; engine không có mặc định | lệnh mặc định theo ngôn ngữ trong engine: trái yêu cầu không phụ thuộc ngôn ngữ, đổi công cụ là đổi kết quả |
| Báo cáo phát hiện | SARIF (đã có `sarif.py`) | định dạng riêng: mỗi công cụ phải có bộ chuyển |
| Phụ thuộc | hai lệnh repo khai: liệt kê (JSON trung tính) và kiểm danh tiếng (JSON trung tính); engine tính phần mới và áp ngưỡng | máy khách PyPI/npm trong engine: gắn engine với ngôn ngữ, cần mạng, phải nâng liên tục |
| Python | bộ đọc `pydeps.py` thành **lệnh liệt kê có sẵn**, đưa ra qua `aw` (cùng định dạng JSON); các checker chỉ đọc JSON | giữ `pydeps` gọi thẳng từ checker: Python thành đường đặc biệt |
| Định danh phát hiện | (nhóm, file, mã luật, băm dòng; không vị trí thì băm thông điệp) | theo số dòng: dời dòng thành “mới” |
| Quét điểm xuất phát | quét lại mỗi lần cuối `implement`; kết quả cũ dùng lại chỉ khi lệnh, phiên bản công cụ không đổi, riêng `sca` không bao giờ dùng lại | dùng lại cả `sca`: dữ liệu lỗ hổng đổi theo ngày mà báo cáo không ghi |

## 5. Thiết kế

### 5.1 Lời khai (sửa SP3c §5.2, mục `Security scans`)

- Thêm `### Group commands`: bảng `Group` (`sast`, `sca`, `iac`, `container`), `Command`, `Report` (`.sarif` hay `.json`, như nhóm khai thêm). Mỗi nhóm một dòng. `none` nếu không có.
- `### Added groups` giữ nguyên; từ nay chạy cùng đường với nhóm có sẵn (hôm nay chỉ nằm ở trạng thái “chưa làm”).
- `### Dependency commands`: bảng `Role` (`list`, `check`), `Command`, `Report` (`.json`). `none` nếu không có.
- `Dependency reputation: off` (kèm lý do) giữ nguyên nghĩa.
- Thêm hai giới hạn vào `Limits`: `Minimum package age (days)` mặc định 14, `Minimum version age (days)` mặc định 7. Chỉ lời khai đổi được; agent không (`CAP-implement-08`).
- `aw init` gợi ý dòng mẫu theo những gì nhìn thấy trong repo (file khai phụ thuộc, Dockerfile, `*.tf`…); chỉ là gợi ý để người đọc, không tự ghi vào lời khai đã duyệt.

### 5.2 Chạy một nhóm

Với mỗi nhóm trong `sast`, `sca`, nhóm khai thêm, và `iac`, `container` khi `scan.groups` thấy loại mã đó ở điểm xuất phát hay thay đổi:

| Trạng thái | Khi nào | Chặn |
|---|---|---|
| `run` | có lệnh, chạy xong, báo cáo đọc được | theo §5.3 |
| `disabled` | lời khai tắt kèm lý do | không (ghi kèm lý do) |
| `not-applicable` | `iac`, `container` mà không có loại mã tương ứng | không |
| `not-declared` | nhóm bật, không có lệnh trong lời khai | có; nói rõ khai ở đâu; mục `group:<tên>` |
| `failed` | công cụ không tìm thấy, thoát mã ngoài 0 và 1, quá giờ, không ghi báo cáo, báo cáo sai hình, công cụ sửa cây mã | có; mục `group:<tên>` kèm lý do |

- Lệnh chạy trên cây điểm xuất phát (nếu đã có mã) và cây thay đổi, bằng đường `machine_runs.run_command` đã có (kiểm cây mã không bị sửa, che PII, hết giờ giết cả cây tiến trình). Mã thoát 0 hay 1 đều được nếu có báo cáo đọc được (công cụ quét hay thoát 1 khi có phát hiện).
- Không có điểm xuất phát hay nhóm `failed` ở đó: mọi phát hiện của nhóm là mới (như `CAP-implement-05`).
- Mã engine không biết `semgrep`, `trivy`… Chỉ có `Command` và SARIF.

### 5.3 So sánh và chặn

- Mỗi `sarif.Result` thành một `Hit` (nhóm, file, mã luật, dòng, băm dòng). Kết quả không có vị trí (hay gặp ở `sca`) lấy băm thông điệp thay băm dòng.
- Mới = không có ở điểm xuất phát theo định danh §4. Chặn khi mới, từ `Blocking severity` trở lên (`sarif.SEVERITIES`, đã có), và không bị tắt tại chỗ (`scan.with_suppression`, mẫu của lời khai).
- Mức nghiêm trọng đọc từ SARIF (`security-severity`, rồi `level`), như `sarif._level` hôm nay.
- Mục chặn: `<nhóm>:<file>#L<n>:<mã luật>` (không vị trí: `<nhóm>:<mã luật>:<băm ngắn>`). Ngoại lệ theo mục, đúng cơ chế `exceptions.py`; khoá nội dung theo băm dòng hay băm thông điệp.
- Bằng chứng (`security.json`): mỗi nhóm kèm trạng thái, tên và phiên bản công cụ (từ SARIF), băm câu lệnh; mỗi phát hiện kèm `new`, `blocking`, `suppressed`. Giá trị secret không bao giờ ghi.

### 5.4 Hợp đồng phụ thuộc

Lệnh `list`, chạy trên cây điểm xuất phát và cây thay đổi, ghi JSON:

```
{"format": "aw-deps/1",
 "dependencies": [{"ecosystem": "npm", "name": "left-pad", "version": "1.3.0", "direct": true, "pinned": true}]}
```

- `direct`: khai trực tiếp trong file khai phụ thuộc (nghĩa ở `CAP-design-02`). `pinned`: file khoá phiên bản ghim nó theo băm của nội dung. Gián tiếp có `direct: false`.
- Tên trường là hợp đồng; hệ sinh thái là chuỗi tự do. Engine so (`ecosystem`, `name`) đúng nguyên văn sau khi cắt khoảng trắng, **không** chuẩn hoá theo quy tắc của ngôn ngữ nào. Cái giá: lệnh `list` phải in tên theo một dạng nhất quán; Python (bộ đọc có sẵn) in tên đã chuẩn hoá.
- **Mới**: trực tiếp ở thay đổi mà không trực tiếp ở điểm xuất phát (hoặc không có điểm xuất phát). **Đổi**: có ở hai nơi nhưng khác `version`.
- Dùng cho: `CAP-implement-08` (§5.5), và thay `pydeps` ở `CAP-implement-09`–`11` và kiểm phiên bản thư viện (`checks/implement.py`).
- Không khai lệnh `list` mà `Dependency reputation` bật: chặn, mục `group:reputation`, nói rõ thiếu lệnh. Repo không có phụ thuộc nào tắt kiểm này kèm lý do. Cái giá: repo ít phụ thuộc phải viết một dòng lời khai.
- Python: bộ đọc `pydeps.py` đưa ra thành lệnh in đúng JSON trên (qua `aw`, tên do người làm đặt); lời khai Python chỉ trỏ tới nó. Checker không còn `import pydeps`.

### 5.5 Kiểm danh tiếng

Lệnh `check` nhận danh sách phụ thuộc cần kiểm (mới hoặc đổi) bằng JSON và ghi JSON:

```
{"format": "aw-reputation/1",
 "results": [{"ecosystem": "npm", "name": "left-pad", "version": "1.3.0",
              "exists": true, "package_first_published": "2016-03-22",
              "version_published": "2021-01-04", "malicious": false}]}
```

- `null` hay thiếu trường nghĩa là “không kiểm được”.
- Engine áp luật, không gọi mạng. Mỗi phụ thuộc mới (trực tiếp) có bốn điều kiểm, mỗi điều một mục chặn `dep:<hệ>:<tên>@<bản>:<điều>`:
  - `exists`: `exists` là `true`;
  - `age`: tuổi gói (hôm nay − `package_first_published`) ≥ `Minimum package age`;
  - `fresh`: tuổi bản (hôm nay − `version_published`) ≥ `Minimum version age`;
  - `pinned`: `pinned` là `true` ở JSON của `list`.
- Mỗi phụ thuộc thêm hay đổi bản, trực tiếp hay gián tiếp: `malicious` phải là `false` (mục `dep:…:malicious`).
- Điều không đạt hay `null` thì chặn; ngoại lệ theo từng mục (`CAP-implement-14`). Ngày hôm nay lấy từ đồng hồ máy chạy; ghi vào bằng chứng.
- Không khai lệnh `check` hay lệnh hỏng: `group:reputation` chặn, như §5.2.
- Cách đưa danh sách vào lệnh (stdin hay đối số cuối) do người làm chọn; yêu cầu: không qua shell, không để lại file trong cây mã.

### 5.6 Các luật bị đụng
| Luật | Thay đổi |
|---|---|
| CAP-implement-05 | chặn thêm phát hiện mới của `sast`, `sca`, `iac`, `container`, nhóm khai thêm; trạng thái `not-declared`/`failed` là mục chặn |
| CAP-implement-06 | không đổi (đã chạy) |
| CAP-implement-08 | thay “chưa làm” bằng §5.5; ghi `đã tắt` khi lời khai tắt |
| CAP-implement-09, 10, 11 | nguồn “phụ thuộc trực tiếp mới” là JSON của `list`, không đọc file riêng của Python |
| CAP-implement-13, 14 | không đổi; mục mới đi qua cùng cơ chế |
| INV-015 | báo cáo, thông điệp, tên gói đi qua lọc secret trước khi ghi |
| INV-017 | lệnh của lời khai chạy trong gói `implement`; mã không thêm lệnh cho agent |

### 5.7 Thử
- Công cụ giả (script nhỏ chạy bằng Python của test, đường dẫn trong nháy: bài học CI Windows) in SARIF và JSON cố định; không cần công cụ thật hay mạng.
- Test hợp đồng với hai “ngôn ngữ” giả (kiểu npm, kiểu cargo): cùng một mã engine, hai lời khai khác nhau, kết quả đúng.
- Test canh phản mục tiêu: không chuỗi tên công cụ, registry hay ngôn ngữ trong mã `src/aw` ngoài bộ đọc Python có sẵn và gợi ý của `aw init`.
- Từng trạng thái §5.2; nhóm `sca` không dùng lại kết quả điểm xuất phát; định danh không đổi khi dời dòng; ngưỡng tuổi gói, tuổi bản, `null`, `pinned`, `malicious`; ngoại lệ theo mục; secret trong thông điệp bị ẩn; công cụ sửa cây mã bị bắt.
- Một lần thử tay trên repo engine với công cụ thật, gộp vào lần thử repo thật của người (ghi vào cuối plan).

## 6. Để người làm quyết
Cấu trúc module, mã lỗi, câu chữ, cách đưa danh sách vào lệnh `check`, tên lệnh `aw` của bộ đọc Python, định dạng băm ngắn trong mục chặn, thời hạn mỗi nhóm.

## 7. Quyết định của agent (người đọc lại khi duyệt)
1. Không có lệnh mặc định trong engine; nhóm bật mà chưa khai thì chặn (§5.2). Cái giá: repo mới phải khai thêm một bước.
2. Hợp đồng JSON `aw-deps/1` và `aw-reputation/1` do mình đặt, không theo chuẩn có sẵn (SBOM, OSV). Lý do: chuẩn có sẵn nặng hơn nhiều so với phần engine cần. Cái giá: công cụ có sẵn cần một bộ chuyển nhỏ do repo viết.
3. Tên gói so nguyên văn, không chuẩn hoá theo ngôn ngữ (§5.4). Cái giá: lệnh `list` sai thì `Library versions` và mục mới/đổi lệch.
4. Ngưỡng mặc định 14 ngày (gói) và 7 ngày (bản) (§5.1); đây là con số do mình chọn, người đổi được ở lời khai.
5. `pydeps.py` giữ thành lệnh liệt kê có sẵn, không bỏ (§5.4). Đây sửa E5 và D-097 điểm 9: Python chỉ còn là một mẫu, không phải đường ưu tiên.
6. `sca` quét lại điểm xuất phát mỗi lần cuối `implement`, không dùng lại (§4). Cái giá: chậm hơn.
7. Mã thoát 0 và 1 đều chấp nhận nếu có báo cáo đọc được (§5.2).
8. Không thêm lời khai cho mẫu tên file IaC/container (§2).
9. Repo không dùng phụ thuộc phải tắt kiểm danh tiếng kèm lý do (§5.4).

## 8. Xong SP4d1 khi
- Người duyệt plan (spec đã duyệt, D-118, kèm sửa SP3c §5.2, `Limits`, E5/D-097.9).
- §1 đạt trên CI ba hệ điều hành; test hợp đồng hai ngôn ngữ giả và test canh phản mục tiêu xanh.
- `CAP-implement-05` (các nhóm), `08`, `09`–`11` không còn “chưa làm”; ghi “chưa làm, thuộc SP4d” trong mã và test được dọn.
- Chặng thử tay trên repo engine đã chạy, kết quả ghi vào plan.
