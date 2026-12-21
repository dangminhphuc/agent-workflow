# SP9 — Tài liệu người dùng: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người dùng cuối cài được `aw` vào repo của họ bằng `aw init` và `python3 aw/aw.py`, biết cách xử lý các lỗi thường gặp, và mọi lệnh cùng thông báo lỗi trong trang đều được máy kiểm lại trên `.pyz` thật.

**Architecture:** Một trang tiếng Việt `docs/guide/cai-dat-va-loi.md` (cài đặt, dự phòng tải tay, bảng lỗi). Một test đọc trang đó, kiểm mọi thông báo lỗi được trích có đúng là thứ wrapper in ra, và chạy các khối lệnh `bash` trong một repo thử với wrapper thật, trỏ `AW_RELEASE_BASE` tới một thư mục cục bộ chứa `.pyz` đã build. Trang `claude-code.md` chỉ thêm một dòng trỏ sang trang này.

**Tech Stack:** Python ≥ 3.9 (test và wrapper chỉ dùng thư viện chuẩn và pytest), git, markdown, GitHub Actions (CI có sẵn).

**Spec:** `docs/specs/SP9-tai-lieu.md` (đã duyệt D-187, D-188). Quyết định cụ thể hơn của plan: `cai-dat-va-loi.md` là **một** trang gồm cả cài đặt và bảng lỗi (D-188 gọi nó là "trang xử lý lỗi riêng"; D-187 mục 1 gọi phần cài đặt trong cùng trang).

## Global Constraints

- Trang người dùng viết tiếng Việt, không có số quyết định (`D-\d+`), không mô tả CI hay quy trình phát hành (spec §4).
- Yêu cầu Python: `>= 3.9` (`pyproject.toml`, `requires-python = ">=3.9"`). Windows: không hỗ trợ (D-139, D-140, D-141); trang nói rõ điều này.
- Lệnh engine trong trang luôn là `python3 aw/aw.py <lệnh>`, không phải `aw` trần (spec SP4d4 §4; `claude-code.md` đã nêu lý do).
- Phiên bản ghi trong trang: `v2.0.0.dev8`.
- Không được có dòng nào giống secret (INV-015) trong trang hay trong test.
- Build `.pyz` phải tái lập được (sorted, LF); plan này không đổi `tools/build.py`.
- `tests/engine/e2e_driver.py` đứng riêng: không import `aw` ngoài `.pyz`.

## Review Focus

1. `aw/repo.md` không có dòng `- Engine:` hoặc khai `TODO` → wrapper dừng, không chạy. Trang phải có đúng thông báo đó. (Task 2)
2. Bản đệm `aw-<phiên bản>-<sha>.pyz` bị sửa hoặc hỏng → wrapper xoá và tải lại, không chạy bản hỏng. (Task 2)
3. Không có mạng và chưa có bản đệm → thông báo có gợi ý `AW_CACHE`; không dùng bản khác. (Task 2)
4. Chạy `python3 aw/aw.py` từ thư mục con của repo → vẫn đọc đúng `aw/repo.md` (đường dẫn tính theo file wrapper, không theo thư mục hiện tại). (Task 2)
5. `aw/aw.py` đã có nội dung khác khi `aw init` chạy → `aw init` báo, không ghi đè. (Task 1)

## Task 1: Harness kiểm trang hướng dẫn

**Files:**
- Create: `tests/engine/guide_helpers.py` (hàm dựng release cục bộ, repo thử, trích khối lệnh)
- Create: `tests/engine/test_guide.py`
- Create: `docs/guide/cai-dat-va-loi.md` (chỉ tiêu đề và câu mở ở task này; nội dung ở task 2)
- Modify: `tests/engine/test_e2e.py` (chuyển hàm lấy `.pyz` sang `tests/engine/pyz.py`, không đổi hành vi)
- Create: `tests/engine/pyz.py` (hàm `built_pyz()` lấy từ `test_e2e.py`: dùng `AW_PYZ` hoặc build bằng `tools/build.py`)

**Interfaces:**
- Consumes: `tools/build.py`; `src/aw/assets/aw_wrapper.py`; `aw init` (đã có, `tests/engine/test_init.py`).
- Produces:
  - `pyz.built_pyz(tmp_path_factory) -> Path`
  - `guide_helpers.runnable_blocks(md: str) -> List[str]`: nội dung các khối ```` ```bash ```` theo thứ tự.
  - `guide_helpers.error_messages(md: str) -> List[str]`: các chuỗi nằm trong dấu backtick ở bảng lỗi (mục `## Lỗi thường gặp`), đã bỏ ký hiệu `…`.
  - `guide_helpers.make_release(root: Path, pyz: Path, version: str) -> Path`: ghi `root/v<version>/aw.pyz` và `root/v<version>/aw.pyz.sha256` (dạng `<hex>  aw.pyz\n`, giống `release.yml`).
  - `guide_helpers.make_repo(root: Path, pin: Optional[str]) -> Path`: `git init` repo thử, ghi `aw/repo.md` với dòng `- Engine: <pin>` (hoặc không có dòng nếu `pin is None`), chép `aw/aw.py` từ `src/aw/assets/aw_wrapper.py` đúng byte.

- [ ] **Step 1: Viết test trích khối và thông báo lỗi**

```python
def test_runnable_blocks_only_bash() -> None:
    md = "```text\nx\n```\n```bash\npython3 aw/aw.py --version\n```\n"
    assert runnable_blocks(md) == ["python3 aw/aw.py --version\n"]

def test_error_messages_come_from_the_table() -> None:
    md = "## Lỗi thường gặp\n\n| Thông báo | Việc cần làm |\n|---|---|\n| `aw.py: không đọc được x` | … |\n"
    assert error_messages(md) == ["aw.py: không đọc được x"]
```

- [ ] **Step 2: Chạy để thấy thất bại**

Run: `pytest tests/engine/test_guide.py -v`
Expected: FAIL, `ImportError` hoặc `NameError` cho `guide_helpers`.

- [ ] **Step 3: Viết `guide_helpers.py` và `pyz.py`**

Hai hàm trích dùng biểu thức chính quy đơn giản trên dòng; `make_release` dùng `hashlib.sha256`. `make_repo` chép byte của `aw_wrapper.py` (đọc bằng `pkgutil` hoặc đường dẫn tương đối từ `src/`). `built_pyz` tách từ `test_e2e.py`, giữ nguyên đường đi `AW_PYZ`.

- [ ] **Step 4: Chạy test trích, thấy PASS**

Run: `pytest tests/engine/test_guide.py -v`
Expected: PASS (2 test).

- [ ] **Step 5: Test `aw init` ghi wrapper byte-giống-nhau**

Thêm vào `test_guide.py`: trong repo git thử (không pin), chạy `python -I -S <pyz> init` từ repo đó; assert `aw/aw.py` tồn tại và bằng byte với `src/aw/assets/aw_wrapper.py`; assert chạy lần hai không đổi file; assert khi `aw/aw.py` có sẵn nội dung khác thì lệnh báo (mã thoát khác 0) và không ghi đè. Thông báo và mã thoát lấy từ kết quả thật; không đoán.

- [ ] **Step 6: Chạy để thấy PASS (hoặc FAIL đúng lý do)**

Run: `AW_PYZ=<đường dẫn .pyz> pytest tests/engine/test_guide.py -v`
Expected: PASS. Nếu `aw init` khác mô tả của spec, sửa trang ở task 2 chứ không sửa test cho khớp trang.

- [ ] **Step 7: Commit**

```bash
git add tests/engine/guide_helpers.py tests/engine/pyz.py tests/engine/test_guide.py tests/engine/test_e2e.py docs/guide/cai-dat-va-loi.md
git commit -m "test: harness kiểm trang hướng dẫn cài đặt"
```

## Task 2: Trang cài đặt và bảng lỗi

**Files:**
- Modify: `docs/guide/cai-dat-va-loi.md`
- Modify: `tests/engine/test_guide.py`

**Interfaces:**
- Consumes: `guide_helpers.*` (Task 1); thông báo lỗi thật của `aw_wrapper.py`: `parse_pin`, `_download`, `ensure_engine`, `main`.
- Produces: trang có các mục theo thứ tự: `## Yêu cầu`, `## Cài đặt`, `## Dự phòng: tải tay`, `## Lỗi thường gặp` (bảng hai cột: `Thông báo` | `Việc cần làm`).

- [ ] **Step 1: Viết test "mọi thông báo trong bảng có thật"**

```python
@pytest.mark.parametrize("scenario", SCENARIOS)  # xem bên dưới
def test_guide_error_is_what_the_wrapper_prints(scenario, built_pyz, tmp_path) -> None:
    ...
```

`SCENARIOS` là bảng ánh xạ từ chuỗi thông báo trong trang sang một kịch bản: `pin=None`; `pin` có `TODO`; `.pyz` trong release bị sửa sau khi tải (`sha256` không khớp); `AW_RELEASE_BASE` trỏ tới thư mục không có bản đó, và `AW_CACHE` rỗng (thông báo tải không được); `AW_CACHE` có bản đệm hỏng. Test phải assert chuỗi trong trang nằm trong stderr của wrapper, và mã thoát là 1. Một chuỗi trong trang không có kịch bản tương ứng là lỗi của test.

- [ ] **Step 2: Chạy để thấy FAIL (trang chưa có bảng)**

Run: `AW_PYZ=<pyz> pytest tests/engine/test_guide.py -k error -v`
Expected: FAIL, bảng rỗng.

- [ ] **Step 3: Viết trang**

Thứ tự mục: `## Yêu cầu` (Python ≥ 3.9; git; Linux được kiểm; Windows chưa hỗ trợ); `## Cài đặt` (trong repo đích: `aw init`, sửa dòng `- Engine:` trong `aw/repo.md`, `aw approve declaration` ở nhánh đích, merge nhánh `aw/setup`; rồi `python3 aw/aw.py --version`); `## Dự phòng: tải tay` (tải `aw.pyz` và `aw.pyz.sha256` từ thẻ Release `v<phiên bản>`, so sha256, đặt `AW_CACHE`); `## Lỗi thường gặp` với bảng dùng đúng chuỗi thông báo mà test đã kiểm. Khối lệnh dùng ```` ```bash ```` để test chạy được; kết quả mong đợi ghi trong ```` ```text ````.

- [ ] **Step 4: Chạy để thấy PASS**

Run: `AW_PYZ=<pyz> pytest tests/engine/test_guide.py -v`
Expected: PASS toàn bộ.

- [ ] **Step 5: Test các khối lệnh `bash` chạy được trong repo thử**

Trong `test_guide.py`: dựng release cục bộ (`make_release`) với phiên bản đọc từ `python -I -S <pyz> --version`; repo thử có pin đúng sha của `.pyz` đó (`make_repo`); đặt `AW_RELEASE_BASE=file://<root>`, `AW_CACHE=<tmp>`; chạy từng khối `runnable_blocks` bằng `bash -e` trong repo thử; mỗi khối phải thoát 0. Kiểm thêm: chạy `python3 aw/aw.py --version` từ thư mục con `aw/` phải vẫn đọc đúng pin (Review Focus 4).

- [ ] **Step 6: Chạy để thấy PASS**

Run: `AW_PYZ=<pyz> pytest tests/engine/test_guide.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add docs/guide/cai-dat-va-loi.md tests/engine/test_guide.py
git commit -m "docs: trang cài đặt và lỗi thường gặp, kiểm bằng test"
```

## Task 3: Liên kết và CI

**Files:**
- Modify: `docs/guide/claude-code.md` (một dòng trỏ tới `cai-dat-va-loi.md` ở mục 1 "Vòng làm việc")
- Modify: `.github/workflows/ci.yml` (bước e2e chạy thêm `tests/engine/test_guide.py`)

**Interfaces:**
- Consumes: `AW_PYZ` (đã có trong CI bước e2e).
- Produces: không có.

- [ ] **Step 1: Đọc bước e2e hiện có trong `ci.yml`** và xác nhận nó đã đặt `AW_PYZ`. Nếu chưa, dừng và báo; không tự thêm bước mới.

- [ ] **Step 2: Sửa `ci.yml`**: thêm `tests/engine/test_guide.py` vào lệnh `pytest -n auto tests/engine/test_e2e.py`.

- [ ] **Step 3: Thêm một dòng vào `claude-code.md`** mục 1: "Chi tiết cài đặt và lỗi thường gặp: `docs/guide/cai-dat-va-loi.md`."

- [ ] **Step 4: Chạy unit suite và kiểm CI cục bộ**

Run: `pytest --ignore=tests/engine/test_e2e.py --ignore=tests/engine/test_guide.py`
Expected: PASS như trước.
Run: `AW_PYZ=<pyz> pytest tests/engine/test_guide.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add .github/workflows/ci.yml docs/guide/claude-code.md
git commit -m "ci: chạy test trang hướng dẫn; liên kết trang cài đặt từ claude-code"
```

## Task 4: Kiểm hai điểm còn mở của D-187

**Files:**
- Modify: `docs/decisions.md` (ghi kết quả thành một entry mới, không sửa D-187)

**Interfaces:**
- Consumes: thẻ Release `v2.0.0.dev8`.
- Produces: kết quả ghi vào `docs/decisions.md` dưới dạng D-189 (hoặc số kế tiếp).

- [ ] **Step 1: Xác nhận thẻ Release có `aw.pyz.sha256`**

Run: `gh release view v2.0.0.dev8 --json assets --jq '.assets[].name'`
Expected: có `aw.pyz` và `aw.pyz.sha256`. Nếu thiếu, dừng và báo người; không sửa workflow trong plan này.

- [ ] **Step 2: Đối chiếu sha256 của asset với bản build cục bộ**

Run: `gh release download v2.0.0.dev8 --pattern 'aw.pyz*' --dir <thư mục tạm>` (thư mục tạm tự tạo, không dùng `/tmp` mặc định nếu có yêu cầu khác), rồi so `sha256sum` với file `.sha256`.
Expected: khớp. Lưu ý: so với `dist/aw.pyz` chỉ đúng nếu build tái lập; ghi kết quả so sánh đó đúng như đo được.

- [ ] **Step 3: Chạy wrapper đầy đủ trên Release thật** — **cần người đồng ý trước** (lần trước người nói không cần chạy thử; ghi rõ trong câu hỏi vì sao cần ở đây: đây là điểm D-187 yêu cầu kiểm trước khi merge trang). Nếu được đồng ý: trong repo thử, `python3 aw/aw.py --version` với pin `v2.0.0.dev8`; expected in ra phiên bản và mã thoát 0.

- [ ] **Step 4: Ghi kết quả vào `docs/decisions.md`** (entry mới, không sửa D-187) và commit.

```bash
git add docs/decisions.md
git commit -m "docs: D-xxx kết quả kiểm Release v2.0.0.dev8 cho trang SP9"
```

## Kết quả đợt hai (2026-12-21, D-193, D-194)

Làm không qua các task của plan này: người uỷ quyền agent tự chọn theo khuyến nghị và tự gộp vào `v2` khi CI của nhánh xanh.

- Trang `docs/guide/sau-khi-merge.md` (mới), với `tests/engine/after_merge_data.py` (các cụm từ engine in), `tests/engine/test_guide_after_merge.py` (7 test: loop ở các điểm e2e không tới) và `tests/engine/test_e2e.py::test_e2e_deploy_10_the_after_merge_page_quotes_the_engine` (trên `.pyz`). Mọi câu trang trích là chữ engine in ở đúng điểm, so không kể phiên bản, mã commit, giờ.
- `claude-code.md`: FIND-20 sửa (việc đã merge không cần `aw sync`); mục "Những chỗ dễ dính lần đầu" (D-172 #6, #7, D-163 #4); dẫn sang trang mới.
- Spec: SP9 (đợt hai, phiên bản `dev9`), SP4d4 §3 (checklist nhân bản bốn file) và §5 (thêm nửa câu), SP4a §5.7 (câu cũ về `Engine`).
- Phát hiện khi viết trang: `operate` không xong nếu hệ thống giám sát không báo tín hiệu nào trong khoảng (`test_the_window_over_with_no_signal_at_all_is_not_done`), và sau lần nhìn cuối máy không nhìn lại nữa; lệnh `signals` của repo engine tránh được điều này nhờ báo chính lần chạy phát hành. Trang ghi cách ra (xem lệnh, sửa, đặt lại `Window`). Để backlog: engine nên có lối thoát rõ ràng cho trường hợp này.
- Còn mở: ví dụ trọn luồng sau khi duyệt lời khai chưa chạy lại từ đầu đến cuối (D-192).

## Ghi chú cho người duyệt

- Chọn "một trang" cho cài đặt và lỗi: D-188 gọi trang là "xử lý lỗi", nhưng spec mục 2 đặt cài đặt trong cùng đợt. Nếu muốn hai trang, tách ở Task 2.
- Task 3 sửa `ci.yml`, một file ngoài phạm vi "tài liệu". Thay đổi nhỏ, nhưng là thay đổi CI; cần người đồng ý khi duyệt plan.
- Task 4 bước 3 chạy wrapper trên Release thật (mạng, tải về) — tách riêng vì người đã nói không cần chạy thử ở lượt trước.

---

**Plan complete and saved to `docs/plans/SP9-tai-lieu.md`.** Please review the plan. Does it capture what you want?

Phương án thực thi:
- **Subagent-driven**: mỗi task một subagent mới, có reviewer kiểm trước khi qua task kế. Kỹ hơn, tốn thêm context.
- **Native**: tôi tự làm cả bốn task trong phiên này, rồi một reviewer kiểm toàn nhánh. Nhanh và rẻ hơn.

Tôi đề xuất **Native**, vì các task gắn chặt (task 2 phụ thuộc helper của task 1, task 4 cần kết quả của cả trước đó), số task ít (4), và lỗi trong trang chỉ gây hại ở mức tài liệu sai, có test bắt được. Bạn đồng ý với plan và chọn phương án nào?
