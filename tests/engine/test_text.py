"""Normalisation and digests (spec SP3a §5.2)."""

from __future__ import annotations

import pytest

from aw.text import digest, normalise, normalise_str, set_digest


def test_crlf_and_bom_do_not_change_digest() -> None:
    assert digest(normalise(b"\xef\xbb\xbfa \r\nb\r\n")) == digest(normalise(b"a\nb\n"))


def test_normalise_rules() -> None:
    assert normalise(b"a\t \rb\n\n\n") == "a\nb\n"
    assert normalise(b"no newline") == "no newline\n"
    assert normalise(b"") == "\n"
    # NFD "e" + combining circumflex becomes the NFC character
    assert normalise("ê".encode("utf-8")) == "ê\n"


def test_normalise_rejects_non_utf8() -> None:
    with pytest.raises(UnicodeDecodeError):
        normalise(b"\xff\xfe a")


def test_normalise_str_is_idempotent() -> None:
    s = normalise_str("x  \r\n\r\ny\r\n\r\n")
    assert s == "x\n\ny\n"
    assert normalise_str(s) == s


def test_digest_shape() -> None:
    d = digest("a\n")
    assert d.startswith("sha256:") and len(d) == len("sha256:") + 64


def test_set_digest_ignores_order_but_not_content() -> None:
    a = {"work-item.md": digest("a\n"), "sources/1.md": digest("b\n")}
    b = {"sources/1.md": digest("b\n"), "work-item.md": digest("a\n")}
    assert set_digest(a) == set_digest(b)
    assert set_digest(a) != set_digest({"work-item.md": digest("a\n")})
    assert set_digest(a) != set_digest({"work-item.md": digest("a\n"), "sources/1.md": digest("c\n")})
