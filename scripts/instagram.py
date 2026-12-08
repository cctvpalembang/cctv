#!/usr/bin/env python3
"""Postingan Instagram terbaru akun PU -> instagram.json (untuk cluster Instagram di halaman CCTV).
Memakai Instagram Graph API "Business Discovery" (resmi Meta): perlu akun Instagram Profesional milik Anda
yang terhubung ke Halaman Facebook, plus token akses. Simpan sebagai GitHub Secrets:
  IG_USER_ID  = ID akun Instagram Profesional Anda (angka)
  IG_TOKEN    = token akses jangka panjang dengan izin instagram_basic & pages_show_list
Tanpa kedua rahasia itu skrip tidak melakukan apa-apa (instagram.json tidak diubah).
Hanya postingan pada tanggal terbaru (WIB) tiap akun yang diambil, maksimal 3."""
import json, os, sys, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

AKUN = ["pu_jalan_sumsel", "kementerianpu", "pu_binamarga"]
MAKS = 3
WIB = timezone(timedelta(hours=7))
API = "https://graph.facebook.com/v21.0/{}?"


def main(out):
    uid, tok = os.environ.get("IG_USER_ID", "").strip(), os.environ.get("IG_TOKEN", "").strip()
    if not uid or not tok:
        print("IG_USER_ID / IG_TOKEN belum diisi; instagram.json tidak diubah", file=sys.stderr)
        return
    try:
        lama = json.load(open(out, encoding="utf-8")).get("akun", {})
    except Exception:
        lama = {}
    data = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sumber": "Instagram", "akun": {}}
    for a in AKUN:
        f = "business_discovery.username(%s){username,media.limit(12){permalink,timestamp,media_type}}" % a
        url = API.format(uid) + urllib.parse.urlencode({"fields": f, "access_token": tok})
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                media = json.load(r)["business_discovery"]["media"]["data"]
        except Exception as e:
            # jangan cetak URL (berisi token)
            print(f"{a}: gagal ({type(e).__name__}: {getattr(e, 'code', '')})", file=sys.stderr)
            if a in lama:
                data["akun"][a] = lama[a]
            continue
        pos = []
        for m in media:
            if not m.get("permalink") or not m.get("timestamp"):
                continue
            t = datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(WIB)
            pos.append({"url": m["permalink"].split("?")[0], "waktu": t.isoformat(), "tgl": t.strftime("%d/%m")})
        pos.sort(key=lambda p: p["waktu"], reverse=True)
        if pos:
            terbaru = pos[0]["waktu"][:10]
            pos = [p for p in pos if p["waktu"][:10] == terbaru][:MAKS]
        data["akun"][a] = {"posts": pos}
        print(f"{a}: {len(pos)} postingan", file=sys.stderr)
    with open(out, "w", encoding="utf-8") as fo:
        json.dump(data, fo, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "instagram.json")
