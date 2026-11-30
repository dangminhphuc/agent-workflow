"""Spec §5.1: python -m aw_compiler check | generate | contract."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from .checks import check_generated, run_checks
from .contract import build_contract, dump_json
from .diagnostics import Diagnostic, format_diag, has_errors, sort_diags
from .generated import render_overview
from .load import GENERATED, load_interface
from .model import Interface
from .streams import utf8_output


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="aw_compiler", description="Kiểm và biên dịch interface/.")
    sub = p.add_subparsers(dest="command", metavar="{check,generate,contract}")
    sub.required = True

    def add(name: str, help_text: str) -> argparse.ArgumentParser:
        c = sub.add_parser(name, help=help_text)
        c.add_argument("--root", default="interface", help="thư mục interface (mặc định: interface)")
        return c

    add("check", "đọc, kiểm, so generated/; mã thoát 1 nếu có lỗi chặn")
    add("generate", "ghi <root>/generated/overview.md")
    add("contract", "ghi contract.json").add_argument("--out", required=True, help="đường dẫn file ra")
    return p


def _load(root_arg: str) -> Tuple[Path, Optional[Interface], List[Diagnostic]]:
    display_root = root_arg.rstrip("/") or root_arg
    root = Path(root_arg)
    iface, diags = load_interface(root, display_root)
    if iface is not None:
        diags = diags + run_checks(iface)
    return root, iface, diags


def _report(diags: List[Diagnostic]) -> None:
    for d in sort_diags(diags):
        print(format_diag(d), file=sys.stderr)


def _write(path: Path, text: str) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    except OSError as e:
        print("aw_compiler: không ghi được %s: %s" % (path, e.strerror or e), file=sys.stderr)
        return False
    return True


def main(argv: Optional[List[str]] = None) -> int:
    utf8_output()
    args = _parser().parse_args(argv)
    root, iface, diags = _load(args.root)
    if args.command == "check":
        if iface is not None and not has_errors(diags):
            diags = diags + check_generated(iface, root)
        _report(diags)
        return 1 if has_errors(diags) else 0
    _report(diags)
    if iface is None or has_errors(diags):
        return 1
    if args.command == "generate":
        ok = _write(root / GENERATED, render_overview(iface))
    else:
        ok = _write(Path(args.out), dump_json(build_contract(iface)))
    return 0 if ok else 1
