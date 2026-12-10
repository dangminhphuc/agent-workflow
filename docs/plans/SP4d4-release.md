# SP4d4 — Wrapper và phát hành engine: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gắn thẻ `v<phiên bản>` thì CI dựng `aw.pyz` và đính vào GitHub Release; repo đích có `aw/aw.py` (do `aw init` ghi) lấy đúng bản đã ghim ở `Engine`, kiểm sha256, rồi chạy; engine tự kiểm sha256 của chính `.pyz`.

**Architecture:** Ba mảnh độc lập. (1) `aw.enginepin` giữ phép so `Engine` với `.pyz` đang chạy, `declaration.parse_declaration` gọi nó. (2) Wrapper là một file Python thư viện chuẩn, nằm trong package `aw` (`src/aw/assets/aw_wrapper.py`) để vào `.pyz` qua `tools/build.py` sẵn có; `aw init` ghi byte-giống-nhau ra `aw/aw.py`. (3) `tools/release_check.py` + `.github/workflows/release.yml` cho phía phát hành.

**Tech Stack:** Python ≥ 3.9 (wrapper chỉ `urllib`, `hashlib`, `subprocess`…), GitHub Actions, pytest, mypy `--strict`.

**Spec:** `docs/specs/SP4d4-release.md` (D-141; **spec còn chờ người duyệt**: chỉ bắt tay làm sau khi duyệt). Khung: `src/aw/init.py` (`engine_line`, `run`), `src/aw/declaration.py` (`parse_declaration`, `_ENGINE`), `tools/build.py` (`_entries`), `.github/workflows/ci.yml`, `tests/engine/test_build.py` (`pyz`, `run_python`), `tests/engine/e2e_driver.py`.

## Global Constraints

- Python ≥ 3.9, `mypy --strict` (mypy phủ cả `src/aw/assets/`), lệnh chạy bằng danh sách tham số, portable Windows (đường dẫn, xuống dòng, nháy), test không đọc git config của người dùng.
- Wrapper chỉ dùng thư viện chuẩn, không import `aw`; giờ chờ mạng 30 giây mỗi lần đọc; tải tối đa 64 MiB (`64 * 1024 * 1024`); mặc định đệm `~/.cache/aw` (hay `$XDG_CACHE_HOME/aw`), `AW_CACHE` ghi đè; `AW_RELEASE_BASE` ghi đè địa chỉ gốc, URL tải là `<base>/v<phiên bản>/aw.pyz`.
- Tên tệp đệm: `aw-<phiên bản>-<sha256>.pyz`; luôn tính lại sha256 khi dùng; ghi tệp tạm cùng thư mục rồi `os.replace`.
- Chạy engine bằng `<python hiện tại> -I -S <tệp đệm> <đối số>` và trả đúng mã thoát.
- Không chạy bản có sha256 khác `Engine`, dù một lần. Không in token hay thông tin xác thực trong URL (INV-015); không tải “bản mới nhất”.
- `.pyz` dựng lặp lại được (spec SP4a §5.8): thêm file đóng gói thì phải sắp xếp, LF, giữ hai lần dựng cùng sha256.
- Mỗi task xong: `.venv/bin/pytest tests --ignore=tests/engine/test_e2e.py && .venv/bin/mypy` sạch, commit kèm dòng `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`, sửa `PROGRESS.md` mục Bước tiếp theo, push `v2`.

## Review Focus

1. Dòng `Engine` có phiên bản kiểu `../../x` hay chứa `/` → dừng, **không** ghép vào đường dẫn hay URL (Task 2).
2. Tải đứt giữa chừng, hay máy chủ trả quá 64 MiB → không để tệp dở ở thư mục đệm, lần sau không chạy nhầm (Task 2).
3. Tệp đệm bị sửa sau khi tải → bị phát hiện, xoá, tải lại; nếu tải lại cũng lệch thì dừng (Task 2).
4. Không mạng và chưa có đệm → lời nói rõ nguyên nhân + gợi ý `AW_CACHE`; không treo quá giờ chờ (Task 2, 3).
5. `.pyz` chạy trực tiếp (không qua wrapper) với `Engine` đúng phiên bản nhưng sha256 khác → từ chối; chạy từ mã nguồn thì không bị chặn (Task 1).

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. **Nguồn của wrapper là `src/aw/assets/aw_wrapper.py`**, đọc bằng `pkgutil.get_data("aw", "assets/aw_wrapper.py")` (chạy được cả từ `.pyz` lẫn từ mã nguồn); không cần đổi `tools/build.py` vì nó đã đóng mọi `*.py` dưới `src/aw`.
2. **Wrapper lỗi thì thoát mã 1**, thông báo bắt đầu bằng `aw.py: ` để phân biệt với lỗi của engine.
3. **Dùng `subprocess.run` chứ không `os.execv`** để cùng một đường chạy với Windows sau này.
4. **`aw init` khi `aw/aw.py` đã có và khác nội dung**: in một dòng báo, không ghi đè, không thất bại (khớp cách xử lý `aw/repo.md`).
5. **`tools/release_check.py <thẻ>`** là hàm nhỏ có test, workflow gọi nó thay vì viết `if` trong YAML.

## File Structure

| File | Việc |
|---|---|
| `src/aw/enginepin.py` (mới) | `running_sha256() -> Optional[str]`, `check_pin(pin: str) -> None` |
| `src/aw/declaration.py` | `parse_declaration` gọi `enginepin.check_pin` sau khi so phiên bản |
| `src/aw/assets/__init__.py`, `src/aw/assets/aw_wrapper.py` (mới) | wrapper: `parse_pin`, `cache_path`, `ensure_engine`, `main` |
| `src/aw/init.py` | `run` ghi `aw/aw.py` |
| `tools/release_check.py` (mới) | `check_tag(tag: str, version: str) -> Optional[str]` + `main` |
| `.github/workflows/release.yml` (mới) | dựng, kiểm, đính vào Release |
| `tests/engine/test_enginepin.py`, `test_wrapper.py`, `test_release_check.py` (mới); `test_init.py`, `test_e2e.py` (sửa) | kiểm chứng |

---

### Task 1: Engine tự kiểm sha256 của `.pyz` (spec §5)

**Files:** Create `src/aw/enginepin.py`; Modify `src/aw/declaration.py:669-681`, `src/aw/init.py` (`engine_line` dùng `enginepin.running_sha256`, một nguồn); Test `tests/engine/test_enginepin.py`, `tests/engine/test_declaration.py`.

**Interfaces:**
- Produces: `running_sha256(archive: Optional[Path] = None) -> Optional[str]` (hex sha256 của `.pyz` đang chạy; `None` khi chạy từ mã nguồn); `check_pin(pin_sha256: str, archive: Optional[Path] = None) -> None` (raise `Refused` khi `running_sha256` không phải `None` mà khác `pin_sha256`).
- Lời từ chối: `"%s khai engine sha256 khác bản đang chạy; chạy đúng bản đã khai hoặc sửa mục `Engine`" % PATH`.

- [ ] **Step 1: Failing tests** (`test_enginepin.py`): `test_from_source_there_is_no_archive_sha` (`running_sha256() is None`); `test_sha_of_a_given_archive` (tệp tạm, so `hashlib`); `test_check_pin_passes_on_match`; `test_check_pin_refuses_on_mismatch` (`pytest.raises(Refused, match="chạy đúng bản đã khai")`); `test_check_pin_is_silent_from_source`. Ở `test_declaration.py`: `test_parse_refuses_a_pin_with_other_sha_when_run_from_archive` (monkeypatch `enginepin.running_sha256` trả `"0"*64`, `Engine` = `<__version__> sha256:<"1"*64>`) và `test_parse_keeps_accepting_any_sha_from_source`.
- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_enginepin.py -q` — đỏ.
- [ ] **Step 3: Implement** theo chữ ký trên; chuyển thân `engine_line` hiện có sang `running_sha256`; `parse_declaration` gọi `check_pin(m.group(2))` ngay sau nhánh so phiên bản (regex `_ENGINE` thêm nhóm bắt sha256). `init.engine_line` giữ nguyên chữ ký, đọc sha qua `running_sha256`.
- [ ] **Step 4:** pytest toàn bộ `tests/engine/test_declaration.py tests/engine/test_init.py tests/engine/test_enginepin.py` — xanh; `mypy` sạch.
- [ ] **Step 5: Commit** `feat: engine tự kiểm sha256 của .pyz so với Engine (SP4d4 task 1)`.

### Task 2: Wrapper — ghim, đệm, tải (spec §4 bước 1–3)

**Files:** Create `src/aw/assets/__init__.py` (rỗng), `src/aw/assets/aw_wrapper.py`; Test `tests/engine/test_wrapper.py`.

**Interfaces:**
- Produces (trong `aw_wrapper.py`): `class WrapperError(Exception)`; `parse_pin(repo_md: str) -> Tuple[str, str]` (phiên bản, sha256; raise `WrapperError` khi thiếu, `TODO`, sai dạng, hay phiên bản không khớp `[0-9A-Za-z][0-9A-Za-z.+-]*`); `cache_dir(env: Mapping[str, str]) -> Path`; `release_base(env: Mapping[str, str]) -> str`; `ensure_engine(version: str, sha256: str, cache: Path, base: str) -> Path` (đường dẫn tệp đệm đã kiểm, tải khi cần); `MAX_BYTES = 64 * 1024 * 1024`; `TIMEOUT = 30`.
- `test_wrapper.py` nạp wrapper bằng `importlib.util.spec_from_file_location` từ `src/aw/assets/aw_wrapper.py`; fixture dựng một `fake.pyz` bất kỳ (bytes cố định) đặt ở `tmp/v<ver>/aw.pyz` và `base = tmp.as_uri()`.

- [ ] **Step 1: Failing tests** — `parse_pin`: `test_parse_pin_reads_the_engine_line`; `test_parse_pin_refuses_todo_missing_or_malformed` (ba ca, `match="Engine"`); `test_parse_pin_refuses_a_version_with_slash_or_dotdot` (`../../x`, `1/2`). `ensure_engine`: `test_downloads_verifies_and_caches` (tệp đệm đúng tên, bytes khớp; không còn tệp tạm trong thư mục); `test_cache_hit_makes_no_request` (đặt `base` trỏ tới thư mục không tồn tại, vẫn trả tệp); `test_tampered_cache_is_dropped_and_fetched_again`; `test_tampered_cache_and_bad_download_stops_with_nothing_left`; `test_sha_mismatch_on_download_stops_and_leaves_no_file` (assert `list(cache.iterdir()) == []`); `test_missing_release_says_which_url_without_credentials` (base `https://user:pw@example.invalid/x` dạng userinfo → thông báo **không** chứa `pw`; dùng `file://` giả lỗi để khỏi cần mạng, và một ca kiểm hàm `_safe_url` riêng); `test_download_over_limit_is_refused` (monkeypatch `MAX_BYTES = 10`, tệp 11 byte; không để tệp dở); `test_interrupted_write_leaves_no_partial_cache_file` (monkeypatch `os.replace` raise `OSError` → không có tệp tên đệm); `test_cache_dir_honours_aw_cache_then_xdg_then_home`.
- [ ] **Step 2:** chạy — đỏ (không có module).
- [ ] **Step 3: Implement** các hàm trên. Tải bằng `urllib.request.urlopen(url, timeout=TIMEOUT)`, đọc từng khối 64 KiB, dừng khi quá `MAX_BYTES`; ghi vào `tempfile.mkstemp(dir=cache)`, băm trong lúc đọc, chỉ `os.replace` khi khớp; mọi nhánh lỗi `os.unlink` tệp tạm (try/finally). Lỗi mạng → `WrapperError("không tải được <url>: <lý do>; đặt AW_CACHE trỏ tới thư mục có sẵn aw-<ver>-<sha>.pyz")`, với URL đã bỏ phần `userinfo` (`urllib.parse.urlsplit`).
- [ ] **Step 4:** `.venv/bin/pytest tests/engine/test_wrapper.py -q` — xanh; `mypy` sạch.
- [ ] **Step 5: Commit** `feat: wrapper aw.py — ghim, đệm, tải có kiểm sha256 (SP4d4 task 2)`.

### Task 3: Wrapper — chạy engine và lời nói (spec §4 bước 4)

**Files:** Modify `src/aw/assets/aw_wrapper.py` (thêm `main`); Test `tests/engine/test_wrapper.py`.

**Interfaces:**
- Consumes: `parse_pin`, `ensure_engine`, `cache_dir`, `release_base` (Task 2).
- Produces: `main(argv: Sequence[str], env: Mapping[str, str], repo_md: Path) -> int`; khối `if __name__ == "__main__": sys.exit(main(sys.argv[1:], os.environ, Path(__file__).resolve().parent / "repo.md"))` (`repo_md` là tham số để test được).

- [ ] **Step 1: Failing tests:** `test_main_runs_engine_and_returns_its_exit_code` (`fake.pyz` là script Python in `argv` rồi `sys.exit(7)`; assert trả 7, stdout có đối số truyền xuống); `test_main_passes_flags_isolated` (script in `sys.flags.isolated` và `sys.flags.no_site` → cả hai `1`); `test_main_stops_with_message_when_engine_is_todo` (trả 1, stderr bắt đầu `aw.py: `, **không** chạy gì); `test_main_prints_nothing_secret_looking` (`scan_secrets`-giống: stderr của mọi ca lỗi không chứa `pw`); `test_main_with_no_network_and_no_cache_names_the_cause` (base `http://127.0.0.1:1` , `TIMEOUT` nhỏ qua monkeypatch; stderr nhắc `AW_CACHE`).
- [ ] **Step 2:** chạy — đỏ.
- [ ] **Step 3: Implement** `main`: bắt `WrapperError` → in `aw.py: <lời>` ra stderr, trả 1; còn lại `subprocess.run([sys.executable, "-I", "-S", str(pyz), *argv]).returncode`.
- [ ] **Step 4:** xanh; `mypy` sạch.
- [ ] **Step 5: Commit** `feat: wrapper chạy engine đã kiểm và trả mã thoát (SP4d4 task 3)`.

### Task 4: `aw init` ghi `aw/aw.py` (spec §4, §6)

**Files:** Modify `src/aw/init.py` (`run`); Test `tests/engine/test_init.py`.

**Interfaces:**
- Consumes: bản wrapper nhúng, đọc qua `pkgutil.get_data("aw", "assets/aw_wrapper.py")`.
- Produces: `init.WRAPPER_PATH = "aw/aw.py"`; `init.wrapper_text() -> str`; `run` ghi file bằng `write_atomic` (kiểm `inside(git, WRAPPER_PATH)`), và thêm một dòng vào kết quả trả về.

- [ ] **Step 1: Failing tests:** `test_init_writes_the_wrapper_byte_identical` (đọc `aw/aw.py` bằng bytes == `wrapper_text()` mã hoá; `aw/aw.py` có trong commit? — **không**, `init` không commit repo.md nên cũng không commit wrapper; assert file tồn tại); `test_init_twice_leaves_the_wrapper_unchanged` (mtime/bytes như cũ, dòng báo “giữ nguyên”); `test_init_reports_but_keeps_a_different_wrapper` (ghi nội dung lạ, chạy lại → file không đổi, một dòng trong kết quả nhắc `aw/aw.py` khác bản nhúng); `test_init_wrapper_from_pyz_matches_source` (dùng fixture `pyz`: chạy `aw init` bằng `.pyz` trong repo tạm, bytes == file nguồn).
- [ ] **Step 2:** chạy — đỏ.
- [ ] **Step 3: Implement** theo chữ ký; câu hướng dẫn cuối của `run` thêm: ``chạy engine ở repo này bằng `python3 aw/aw.py <lệnh>` ``.
- [ ] **Step 4:** `.venv/bin/pytest tests/engine/test_init.py -q` — xanh; `test_repro.py` (hai lần dựng cùng sha256) vẫn xanh.
- [ ] **Step 5: Commit** `feat: aw init ghi aw/aw.py (SP4d4 task 4)`.

### Task 5: Phát hành bằng thẻ (spec §3)

**Files:** Create `tools/release_check.py`, `.github/workflows/release.yml`; Test `tests/engine/test_release_check.py`.

**Interfaces:**
- Produces: `check_tag(tag: str, version: str) -> Optional[str]` (`None` khi `tag == "v" + version`, còn lại câu lỗi tiếng Việt); `main(argv: Optional[List[str]] = None) -> int` nhận `<thẻ>`, lấy `aw.__version__` từ `src/`, in lỗi ra stderr, trả 1 khi lệch.

- [ ] **Step 1: Failing tests:** `test_matching_tag_is_ok` (`("v2.0.0.dev0", "2.0.0.dev0")`); `test_tag_without_v_is_refused`; `test_other_version_is_refused_and_says_both`; `test_main_reads_the_package_version` (`main(["v" + aw.__version__]) == 0`, `main(["v0"]) == 1`).
- [ ] **Step 2:** chạy — đỏ.
- [ ] **Step 3: Implement** `release_check.py` (chèn `src` vào `sys.path` như `tools/build.py`). `release.yml`: `on: push: tags: ["v*"]`, `permissions: contents: write`, một job `ubuntu-24.04` Python 3.x, các bước **một lệnh mỗi bước**: `python tools/release_check.py "$GITHUB_REF_NAME"`; `pip install -r requirements-dev.txt -e .`; `python -m aw_compiler check --root interface`; build hai lần (`dist/aw.pyz`, `dist/again.pyz`); so sha256 (lệnh một dòng như `ci.yml`); `python -I -S dist/aw.pyz --version`; tạo `dist/aw.pyz.sha256` (`<hex>  aw.pyz`); `gh release create "$GITHUB_REF_NAME" dist/aw.pyz dist/aw.pyz.sha256 --verify-tag --title "$GITHUB_REF_NAME" --notes ""` (`GH_TOKEN: ${{ github.token }}`). Không bước nào in token.
- [ ] **Step 4:** pytest xanh; `actionlint .github/workflows/release.yml` nếu có cài (bỏ qua, ghi rõ, nếu không); `python tools/release_check.py v2.0.0.dev0` trả 0.
- [ ] **Step 5: Commit** `feat: release.yml và kiểm thẻ khớp phiên bản (SP4d4 task 5)`.

### Task 6: e2e, tài liệu, đóng lát

**Files:** Modify `tests/engine/test_e2e.py`, `tests/engine/e2e_driver.py` (chỉ nếu cần; giữ độc lập, chỉ import `aw` từ `.pyz`), `.github/workflows/ci.yml` (sửa chú thích Windows: wrapper đã có, quay lại Windows là việc riêng), `PROGRESS.md`, `docs/decisions.md`.

- [ ] **Step 1: Failing e2e** `test_wrapper_runs_the_pinned_pyz`: `aw init` bằng `.pyz` trong repo tạm; thay `TODO` ở `Engine` bằng dòng ghim `.pyz` thật (`engine_line` của chính nó); đặt `.pyz` ở `<tmp>/v<ver>/aw.pyz`; chạy `python3 aw/aw.py --version` với `AW_RELEASE_BASE=<tmp>.as_uri()`, `AW_CACHE=<tmp cache>` → `aw.__version__` ở stdout, mã 0, tệp đệm đúng tên; chạy lần hai với `AW_RELEASE_BASE` trỏ nơi không có gì vẫn đạt (đệm); sửa một byte của tệp đệm và `AW_RELEASE_BASE` hỏng → mã 1, stderr `aw.py: `, tệp đệm đã bị xoá.
- [ ] **Step 2:** `.venv/bin/python tools/build.py --out dist/aw.pyz && AW_PYZ=dist/aw.pyz .venv/bin/pytest tests/engine/test_e2e.py -k wrapper -v` — đỏ trước, xanh sau Task 1–4.
- [ ] **Step 3:** chạy cả bộ: `pytest tests --ignore=tests/engine/test_e2e.py`, `mypy`, `python -m aw_compiler check --root interface`, hai lần dựng cùng sha256.
- [ ] **Step 4:** `PROGRESS.md`: bảng dự án con SP4d4 = code xong; **Bước tiếp theo** = người thử thật (gắn thẻ `v2.0.0.dev0` ở một repo/nhánh thử hay trên GitHub, xem Release có hai file, chạy `python3 aw/aw.py --version` ở repo đích sạch không có mã nguồn engine) rồi SP5a spec. `docs/decisions.md` thêm D-142 “duyệt plan SP4d4” **chỉ khi người đã duyệt**.
- [ ] **Step 5: Commit** `feat: e2e wrapper và đóng SP4d4 (SP4d4 task 6)`, push `v2`.

## Self-review

- Spec §3 → Task 5; §4 → Task 2, 3, 4; §5 → Task 1; §6 → test từng task + e2e Task 6; §7 điều 1–6 → mục "Chỗ plan tự đặt thêm" và Global Constraints.
- Tên dùng nhất quán: `parse_pin`, `ensure_engine`, `cache_dir`, `release_base`, `main(argv, env, repo_md)`, `running_sha256`, `check_pin`, `check_tag`.
- Chưa làm (đúng spec): chữ ký/provenance, Windows, `Release: yes`, tự nâng cấp.
