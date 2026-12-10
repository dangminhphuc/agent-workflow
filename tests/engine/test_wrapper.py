"""The wrapper `aw/aw.py` a target repo runs (spec SP4d4 §4): pin, cache, download, run."""

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Tuple

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "aw" / "assets" / "aw_wrapper.py"
VERSION = "2.0.0.dev0"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("aw_wrapper_under_test", str(SRC))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def w() -> ModuleType:
    return load()


def release(tmp_path: Path, body: bytes = b"print('engine')\n") -> Tuple[str, str, Path]:
    """A fake release folder: returns (base uri, sha256 of body, cache folder)."""
    folder = tmp_path / "rel" / ("v" + VERSION)
    folder.mkdir(parents=True)
    (folder / "aw.pyz").write_bytes(body)
    cache = tmp_path / "cache"
    return (tmp_path / "rel").as_uri(), hashlib.sha256(body).hexdigest(), cache


def pin(version: str, sha: str) -> str:
    return "# Repository declaration\n- Format: 1\n- Engine: %s sha256:%s\n\n## Limits\nnone\n" % (version, sha)


def test_parse_pin_reads_the_engine_line(w: ModuleType) -> None:
    assert w.parse_pin(pin(VERSION, "a" * 64)) == (VERSION, "a" * 64)


@pytest.mark.parametrize(
    "text",
    [
        "# x\n- Format: 1\n",
        "# x\n- Engine: TODO\n",
        "# x\n- Engine: 1.0 sha256:abc\n",
        "# x\n- Engine: 1.0 sha256:" + "A" * 64 + "\n",
    ],
)
def test_parse_pin_refuses_todo_missing_or_malformed(w: ModuleType, text: str) -> None:
    with pytest.raises(w.WrapperError, match="Engine"):
        w.parse_pin(text)


@pytest.mark.parametrize("version", ["../../x", "1/2", "1\\2", "-1", ".1"])
def test_parse_pin_refuses_a_version_with_slash_or_dotdot(w: ModuleType, version: str) -> None:
    with pytest.raises(w.WrapperError, match="Engine"):
        w.parse_pin(pin(version, "a" * 64))


def test_downloads_verifies_and_caches(w: ModuleType, tmp_path: Path) -> None:
    base, sha, cache = release(tmp_path)
    got = w.ensure_engine(VERSION, sha, cache, base)
    assert got == cache / ("aw-%s-%s.pyz" % (VERSION, sha))
    assert got.read_bytes() == b"print('engine')\n"
    assert sorted(p.name for p in cache.iterdir()) == [got.name]


def test_cache_hit_makes_no_request(w: ModuleType, tmp_path: Path) -> None:
    base, sha, cache = release(tmp_path)
    first = w.ensure_engine(VERSION, sha, cache, base)
    assert w.ensure_engine(VERSION, sha, cache, (tmp_path / "nowhere").as_uri()) == first


def test_tampered_cache_is_dropped_and_fetched_again(w: ModuleType, tmp_path: Path) -> None:
    base, sha, cache = release(tmp_path)
    got = w.ensure_engine(VERSION, sha, cache, base)
    got.write_bytes(b"evil")
    again = w.ensure_engine(VERSION, sha, cache, base)
    assert again.read_bytes() == b"print('engine')\n"


def test_tampered_cache_and_bad_download_stops_with_nothing_left(w: ModuleType, tmp_path: Path) -> None:
    base, sha, cache = release(tmp_path)
    got = w.ensure_engine(VERSION, sha, cache, base)
    got.write_bytes(b"evil")
    (tmp_path / "rel" / ("v" + VERSION) / "aw.pyz").write_bytes(b"also evil")
    with pytest.raises(w.WrapperError, match="sha256"):
        w.ensure_engine(VERSION, sha, cache, base)
    assert list(cache.iterdir()) == []


def test_sha_mismatch_on_download_stops_and_leaves_no_file(w: ModuleType, tmp_path: Path) -> None:
    base, _, cache = release(tmp_path)
    with pytest.raises(w.WrapperError, match="sha256"):
        w.ensure_engine(VERSION, "f" * 64, cache, base)
    assert list(cache.iterdir()) == []


def test_missing_release_names_the_url(w: ModuleType, tmp_path: Path) -> None:
    cache = tmp_path / "cache"
    with pytest.raises(w.WrapperError, match="AW_CACHE") as e:
        w.ensure_engine(VERSION, "f" * 64, cache, (tmp_path / "nowhere").as_uri())
    assert "aw.pyz" in str(e.value)


def test_url_credentials_are_never_printed(w: ModuleType) -> None:
    assert "pw" not in w._safe_url("https://user:pw@example.invalid/x/aw.pyz")
    assert "example.invalid/x/aw.pyz" in w._safe_url("https://user:pw@example.invalid/x/aw.pyz")


def test_download_over_limit_is_refused(w: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base, sha, cache = release(tmp_path, b"x" * 11)
    monkeypatch.setattr(w, "MAX_BYTES", 10)
    with pytest.raises(w.WrapperError, match="quá"):
        w.ensure_engine(VERSION, sha, cache, base)
    assert list(cache.iterdir()) == []


def test_interrupted_write_leaves_no_partial_cache_file(w: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base, sha, cache = release(tmp_path)

    def boom(src: object, dst: object) -> None:
        raise OSError("disk")

    monkeypatch.setattr(w.os, "replace", boom)
    with pytest.raises(w.WrapperError):
        w.ensure_engine(VERSION, sha, cache, base)
    assert list(cache.iterdir()) == []


def test_cache_dir_honours_aw_cache_then_xdg_then_home(w: ModuleType, tmp_path: Path) -> None:
    assert w.cache_dir({"AW_CACHE": str(tmp_path / "a"), "XDG_CACHE_HOME": str(tmp_path / "x")}) == tmp_path / "a"
    assert w.cache_dir({"XDG_CACHE_HOME": str(tmp_path / "x")}) == tmp_path / "x" / "aw"
    assert w.cache_dir({}) == Path.home() / ".cache" / "aw"


def test_release_base_default_and_override(w: ModuleType) -> None:
    assert w.release_base({"AW_RELEASE_BASE": "file:///x/"}) == "file:///x"
    assert w.release_base({}).startswith("https://")


def run_main(w: ModuleType, tmp_path: Path, body: bytes, args: Tuple[str, ...] = ()) -> Tuple[int, str, str]:
    base, sha, cache = release(tmp_path, body)
    repo_md = tmp_path / "repo.md"
    repo_md.write_text(pin(VERSION, sha), encoding="utf-8")
    return _call(w, repo_md, {"AW_CACHE": str(cache), "AW_RELEASE_BASE": base}, args)


def _call(w: ModuleType, repo_md: Path, env: dict, args: Tuple[str, ...]) -> Tuple[int, str, str]:  # type: ignore[type-arg]
    import contextlib
    import io

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(err):
        code = w.main(list(args), env, repo_md)
    return code, out.getvalue(), err.getvalue()


def test_main_runs_engine_and_returns_its_exit_code(w: ModuleType, tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    body = b"import sys\nprint('args', sys.argv[1:])\nsys.exit(7)\n"
    code, _, _ = run_main(w, tmp_path, body, ("status", "--x"))
    assert code == 7
    assert "args ['status', '--x']" in capfd.readouterr().out


def test_main_passes_flags_isolated(w: ModuleType, tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    body = b"import sys\nprint('flags', sys.flags.isolated, sys.flags.no_site)\n"
    assert run_main(w, tmp_path, body)[0] == 0
    assert "flags 1 1" in capfd.readouterr().out


def test_main_stops_with_message_when_engine_is_todo(w: ModuleType, tmp_path: Path) -> None:
    repo_md = tmp_path / "repo.md"
    repo_md.write_text("# x\n- Engine: TODO\n", encoding="utf-8")
    code, _, err = _call(w, repo_md, {"AW_CACHE": str(tmp_path / "c")}, ())
    assert code == 1 and err.startswith("aw.py: ") and "Engine" in err
    assert not (tmp_path / "c").exists()


def test_main_without_repo_md_says_so(w: ModuleType, tmp_path: Path) -> None:
    code, _, err = _call(w, tmp_path / "none.md", {}, ())
    assert code == 1 and err.startswith("aw.py: ")


def test_main_with_no_network_and_no_cache_names_the_cause(w: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(w, "TIMEOUT", 1)
    repo_md = tmp_path / "repo.md"
    repo_md.write_text(pin(VERSION, "a" * 64), encoding="utf-8")
    env = {"AW_CACHE": str(tmp_path / "c"), "AW_RELEASE_BASE": "http://user:pw@127.0.0.1:1"}
    code, _, err = _call(w, repo_md, env, ())
    assert code == 1 and "AW_CACHE" in err and "pw" not in err


def test_a_download_cut_short_is_refused_and_leaves_nothing(w: ModuleType, tmp_path: Path) -> None:
    import http.server
    import threading

    class Cut(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Length", "100")
            self.end_headers()
            self.wfile.write(b"only ten b")

        def log_message(self, *args: object) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Cut)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        cache = tmp_path / "cache"
        with pytest.raises(w.WrapperError, match="sha256"):
            w.ensure_engine(VERSION, "a" * 64, cache, "http://127.0.0.1:%d" % server.server_address[1])
        assert list(cache.iterdir()) == []
    finally:
        server.shutdown()
        server.server_close()
