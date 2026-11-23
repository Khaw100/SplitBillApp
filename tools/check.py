#!/usr/bin/env python3
"""Check deterministik SplitBill.

Tiap rule = koreksi review yang dulu diulang. Pesan gagal sudah memuat
perbaikannya; jangan pindahkan aturan ini ke dokumentasi.

    python3 tools/check.py
    python3 tools/check.py --list
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = ROOT / "api" / "main.py"
WEB = ROOT / "web"
TW_CSS = WEB / "public" / "tw.css"
CSS_SOURCES = [*WEB.glob("app/**/*.tsx"), *WEB.glob("app/**/*.css"), *WEB.glob("components/**/*.tsx")]

PUBLIC_ROUTE_PREFIXES = ("/auth/", "/pay/", "/share/", "/proof/")
PRIVACY_KEYS = {"accounts", "phone"}
# Satu-satunya tempat data pribadi boleh disusun: sumbernya dan pemfilter role.
PRIVACY_FUNCS = {"read_settings", "_host_of"}

findings: list[tuple[str, str, str]] = []


def fail(rule: str, where: str, msg: str) -> None:
    findings.append((rule, where, msg))


# ------------------------------------------------------------------ R1
def check_tailwind_stale() -> None:
    """dev tidak membangun tw.css; kelas baru tidak akan muncul tanpa rebuild."""
    if not TW_CSS.exists():
        return
    newest = max((p.stat().st_mtime for p in CSS_SOURCES if p.is_file()), default=0)
    built = TW_CSS.stat().st_mtime
    if newest > built:
        fresh = max(
            (p for p in CSS_SOURCES if p.is_file()), key=lambda p: p.stat().st_mtime
        )
        fail(
            "R1 tailwind-stale",
            "web/public/tw.css",
            f"{fresh.relative_to(ROOT)} lebih baru dari tw.css, jadi class baru tidak ikut ter-compile. "
            "Jalankan: cd web && npx @tailwindcss/cli -i app/globals.css -o public/tw.css --minify",
        )


# ------------------------------------------------------------------ R2
def check_host_privacy() -> None:
    """Akun bank + nomor HP hanya boleh keluar lewat _host_of() saat host adalah owner."""
    tree = ast.parse(API.read_text(encoding="utf-8"), filename=str(API))
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        if node.name in PRIVACY_FUNCS:
            continue
        for child in ast.walk(node):
            if not isinstance(child, ast.Dict):
                continue
            for key in child.keys:
                if isinstance(key, ast.Constant) and key.value in PRIVACY_KEYS:
                    fail(
                        "R2 host-privacy",
                        f"api/main.py:{key.lineno}",
                        f"`{key.value}` disusun di {node.name}(), bukan lewat _host_of(). "
                        "Kirim payload host via _host_of(d) supaya akun/phone hilang untuk host non-owner.",
                    )


# ------------------------------------------------------------------ R3
def check_route_auth() -> None:
    """Endpoint /bills/* wajib bergantung pada user login; hanya pay/share/proof yang publik."""
    text = API.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(API))
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        paths = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.args:
                arg = dec.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    paths.append(arg.value)
        for path in paths:
            if path.startswith(PUBLIC_ROUTE_PREFIXES):
                continue
            body = ast.get_source_segment(text, node) or ""
            if "require_user" not in body and "current_user(" not in body:
                fail(
                    "R3 route-auth",
                    f"api/main.py:{node.lineno}",
                    f"{path} tidak memakai require_user/current_user: siapa pun bisa memanggilnya. "
                    "Tambahkan `user: str = Depends(require_user)` atau daftarkan path sebagai publik di check ini.",
                )


CHECKS = [
    ("R1 tailwind-stale", check_tailwind_stale),
    ("R2 host-privacy", check_host_privacy),
    ("R3 route-auth", check_route_auth),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    if args.list:
        for name, fn in CHECKS:
            print(f"{name:<20} {fn.__doc__}")
        return 0
    for _, fn in CHECKS:
        fn()
    if not findings:
        print(f"check: OK ({len(CHECKS)} rule)")
        return 0
    for rule, where, msg in findings:
        print(f"FAIL {rule:<18} {where}")
        print(f"     {msg}")
    print(f"\n{len(findings)} pelanggaran. Perbaiki kode, jangan matikan check.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
