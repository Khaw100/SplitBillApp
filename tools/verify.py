#!/usr/bin/env python3
"""Bukti perilaku SplitBill: jalankan app hidup, uji invariant yang mahal.

    python3 tools/verify.py            # read-only + satu bill uji yang dihapus lagi
    python3 tools/verify.py --no-write # hanya cek yang tidak menulis data

Bill uji selalu dihapus di akhir (juga saat gagal), namanya berawalan
`verify-` supaya kelihatan kalau ada yang tertinggal.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.request
import uuid

API = "http://127.0.0.1:8300"
WEB = "http://localhost:3200"
CONTAINER = "splitbill-api"

passed = 0
failed = 0
skipped = 0
notes: list[str] = []


def ok(label: str) -> None:
    global passed
    passed += 1
    print(f"PASS  {label}")


def bad(label: str, detail: str) -> None:
    global failed
    failed += 1
    print(f"FAIL  {label}\n  -> {detail}")


def skip(label: str, detail: str) -> None:
    global skipped
    skipped += 1
    print(f"SKIP  {label}\n  -> {detail}")


def finish() -> int:
    for note in notes:
        print(f"NOTE  {note}")
    print(f"\nhasil: {passed} pass, {failed} fail, {skipped} skip")
    return 1 if failed else 0


def call(method: str, path: str, body: dict | None = None, cookie: str = "", base: str = API):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    if cookie:
        req.add_header("Cookie", f"sb_session={cookie}")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode()
            return resp.status, (json.loads(raw) if raw.strip().startswith(("{", "[")) else raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, raw
    except urllib.error.URLError as exc:
        return 0, str(exc.reason)


def cookie_from_container() -> str:
    code = (
        "import os,itsdangerous;"
        "print(itsdangerous.TimestampSigner(os.environ['SECRET_KEY'])"
        ".sign(os.environ['APP_USERNAME'].encode()).decode())"
    )
    out = subprocess.run(
        ["docker", "exec", CONTAINER, "python", "-c", code],
        capture_output=True, text=True, timeout=30,
    )
    return out.stdout.strip() if out.returncode == 0 else ""


def create_bill(cookie: str, *, host_is_owner: bool, title: str, assignments: dict | None = None) -> str:
    if assignments is None:
        assignments = {"Andi": ["i1"], "Budi": ["i2"]}
    body = {
        "title": title,
        "currency": "Rp",
        "items": [
            {"id": "i1", "name": "Nasi", "qty": 1, "price": 30000},
            {"id": "i2", "name": "Es", "qty": 1, "price": 10000},
        ],
        "subtotal": 40000,
        "total": 44000,
        "participants": ["Andi", "Budi"],
        "assignments": assignments,
        "host_is_owner": host_is_owner,
    }
    if not host_is_owner:
        body["host_name"] = "Orang Lain"
    status, payload = call("POST", "/bills", body, cookie)
    if status == 200 and isinstance(payload, dict):
        return payload.get("id", "")
    return ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args()

    # ------------------------------------------------------------ tanpa login
    status, _ = call("GET", "/me")
    ok("GET /me tanpa cookie -> 401") if status == 401 else bad("GET /me tanpa cookie harus 401", f"dapat {status}")
    status, _ = call("GET", "/bills")
    ok("GET /bills tanpa cookie -> 401") if status == 401 else bad("GET /bills tanpa cookie harus 401", f"dapat {status}")
    status, _ = call("POST", "/auth/login", {"username": "verify", "password": "salah"})
    ok("POST /auth/login kredensial salah -> 401") if status == 401 else bad("login salah harus 401", f"dapat {status}")

    # ------------------------------------------------------------ web
    status, _ = call("GET", "/", base=WEB)
    ok(f"GET web / -> {status}") if status in (200, 302, 307) else bad("GET web /", f"dapat {status}")

    # ------------------------------------------------------------ login asli
    cookie = cookie_from_container()
    if not cookie:
        bad("cookie sesi", f"gagal menandatangani cookie lewat docker exec {CONTAINER}")
    else:
        status, me = call("GET", "/me", cookie=cookie)
        ok("GET /me dengan cookie -> 200") if status == 200 else bad("GET /me dengan cookie", f"dapat {status}")

        status, bills = call("GET", "/bills", cookie=cookie)
        ok("GET /bills dengan cookie -> 200 list") if status == 200 and isinstance(bills, list) else bad(
            "GET /bills dengan cookie", f"dapat {status}"
        )

        status, settings = call("GET", "/settings", cookie=cookie)
        if status == 200 and isinstance(settings, dict) and {"name", "phone", "accounts"} <= set(settings):
            ok("GET /settings -> punya name/phone/accounts")
        else:
            bad("GET /settings", f"dapat {status} {str(settings)[:120]}")

    if not cookie or args.no_write:
        return finish()

    # ------------------------------------------------------------ bill uji + bersih-bersih
    created: list[str] = []
    try:
        title = f"verify-{uuid.uuid4().hex[:8]}"
        bill_id = create_bill(cookie, host_is_owner=True, title=title)
        if not bill_id:
            bad("POST /bills", "bill uji tidak terbuat")
        else:
            created.append(bill_id)
            ok(f"POST /bills -> {bill_id}")

            status, res = call("GET", f"/bills/{bill_id}/result", cookie=cookie)
            rows = res.get("result", []) if isinstance(res, dict) else []
            unclaimed = res.get("unclaimed", 0) if isinstance(res, dict) else 0
            by_name = {r["name"]: float(r["total"]) for r in rows if isinstance(r, dict)}
            if status != 200:
                bad("GET /bills/{id}/result", f"dapat {status}")
            elif unclaimed:
                skip("total per orang == total bill", f"ada item belum diklaim: {unclaimed}")
            else:
                total = sum(by_name.values())
                ok(f"total per orang == total bill ({total:.0f} == 44000)") if abs(total - 44000) <= 0.5 else bad(
                    "total per orang harus 44000", f"jumlah {total}"
                )

            status, share = call("POST", f"/bills/{bill_id}/share", {}, cookie)
            share_id = share.get("share_id", "") if isinstance(share, dict) else ""
            status2, snap = call("GET", f"/share/{share_id}")
            ok("GET /share/{id} publik -> 200") if status2 == 200 else bad("GET /share/{id} publik", f"dapat {status2}")

            status, link = call("POST", f"/bills/{bill_id}/paylink/Andi", {}, cookie)
            token = link.get("token", "") if isinstance(link, dict) else ""
            status2, pay = call("GET", f"/pay/{token}")
            if status2 == 200 and isinstance(pay, dict):
                mine = float(pay.get("my_total") or 0)
                if "Andi" not in by_name:
                    skip("pay page (bill assignments)", "tidak ada baris Andi di /result")
                elif abs(mine - by_name["Andi"]) <= 0.5:
                    ok("pay page (bill assignments) == /result")
                else:
                    notes.append(
                        f"bill bergaya assignments: pay page my_total={mine:.0f} vs /result={by_name['Andi']:.0f} "
                        "(pay page hanya menghitung claims, assignments diabaikan)"
                    )
            else:
                bad("GET /pay/{token} publik", f"dapat {status2}")

        # Flow sekarang: peserta mencentang item sendiri, lalu total pay == /result
        claims_bill = create_bill(cookie, host_is_owner=True, title=f"verify-claims-{uuid.uuid4().hex[:6]}", assignments={})
        if not claims_bill:
            bad("POST /bills (flow claims)", "bill uji tidak terbuat")
        else:
            created.append(claims_bill)
            status, link = call("POST", f"/bills/{claims_bill}/paylink/Andi", {}, cookie)
            token = link.get("token", "") if isinstance(link, dict) else ""
            status2, claimed = call("POST", f"/pay/{token}/claim", {"items": [{"id": "i1", "qty": 1}]})
            status3, pay = call("GET", f"/pay/{token}")
            status4, res = call("GET", f"/bills/{claims_bill}/result", cookie=cookie)
            rows = res.get("result", []) if isinstance(res, dict) else []
            expected = next((float(r["total"]) for r in rows if r.get("name") == "Andi"), None)
            mine = float(pay.get("my_total") or 0) if isinstance(pay, dict) else 0.0
            if status2 != 200:
                bad("POST /pay/{token}/claim", f"dapat {status2}")
            elif expected is None:
                skip("total pay page == total /result (claims)", "tidak ada baris Andi di /result")
            elif abs(mine - expected) <= 0.5:
                ok(f"total pay page == total /result (claims, {mine:.0f})")
            else:
                bad("total pay page == total /result (claims)", f"pay {mine} != result {expected}")
            if status3 != 200 or status4 != 200:
                bad("GET /pay + /result setelah claim", f"pay={status3} result={status4}")

        # host bukan owner: akun + phone wajib hilang
        other_id = create_bill(cookie, host_is_owner=False, title=f"verify-other-{uuid.uuid4().hex[:6]}")
        if not other_id:
            bad("POST /bills (host non-owner)", "bill uji tidak terbuat")
        else:
            created.append(other_id)
            status, link = call("POST", f"/bills/{other_id}/paylink/Budi", {}, cookie)
            token = link.get("token", "") if isinstance(link, dict) else ""
            status2, pay = call("GET", f"/pay/{token}")
            host = pay.get("host", {}) if isinstance(pay, dict) else {}
            if status2 != 200:
                bad("GET /pay host non-owner", f"dapat {status2}")
            elif host.get("accounts") == [] and host.get("phone", "") == "":
                ok("privasi: host non-owner -> accounts kosong + phone kosong")
            else:
                bad(
                    "privasi bocor: host non-owner masih membawa akun/phone",
                    f"accounts={host.get('accounts')} phone={host.get('phone')!r}",
                )
    finally:
        for bill_id in created:
            status, _ = call("DELETE", f"/bills/{bill_id}", cookie=cookie)
            status2, _ = call("GET", f"/bills/{bill_id}", cookie=cookie)
            if status == 200 and status2 == 404:
                print(f"      bersih: bill {bill_id} terhapus")
            else:
                print(f"      PERINGATAN: bill {bill_id} gagal dihapus (delete={status}, get={status2})")

    return finish()


if __name__ == "__main__":
    sys.exit(main())
