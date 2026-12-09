#!/usr/bin/env python3
"""Hasil sepak bola HARI INI dan KEMARIN (WIB): Liga Indonesia, Italia, Inggris, Spanyol, Liga Champions, antar negara -> bola.json.
Sumber: API scoreboard publik ESPN (tanpa kunci). Liga tanpa laga selesai pada dua hari itu tidak ditampilkan."""
import json, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{}/scoreboard?dates={}"
LIGA = [
    ("Liga Indonesia", ["idn.1"]),
    ("Liga Italia", ["ita.1"]),
    ("Liga Inggris", ["eng.1"]),
    ("Liga Spanyol", ["esp.1"]),
    ("Liga Champions", ["uefa.champions"]),
    ("Antar negara", ["fifa.friendly", "fifa.world", "uefa.nations", "fifa.worldq.uefa", "fifa.worldq.afc",
                      "aff.championship", "afc.asian.cup", "caf.nations", "uefa.euro", "conmebol.america"]),
]
MAKS = 12
WIB = timezone(timedelta(hours=7))


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (cctv-palembang)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("events", [])


def hasil(ev):
    if not ev.get("status", {}).get("type", {}).get("completed"):
        return None
    k = (ev.get("competitions") or [{}])[0]
    tim = {c.get("homeAway"): c for c in k.get("competitors", [])}
    h, a = tim.get("home"), tim.get("away")
    if not h or not a:
        return None
    nm = lambda c: c.get("team", {}).get("shortDisplayName") or c.get("team", {}).get("displayName") or "?"
    t = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(WIB)
    return {"id": ev.get("id"), "waktu": t.isoformat(), "tgl": t.strftime("%d/%m"), "kandang": nm(h), "tandang": nm(a),
            "skor": f"{h.get('score', '?')}-{a.get('score', '?')}"}


def main(out):
    kini = datetime.now(WIB)
    boleh = {kini.strftime("%d/%m"), (kini - timedelta(days=1)).strftime("%d/%m")}
    # tanggal ESPN memakai zona AS, jadi ambil rentang sedikit lebih lebar lalu saring per tanggal WIB
    tanggal = [(kini + timedelta(days=d)).strftime("%Y%m%d") for d in (0, -1, -2)]
    data = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sumber": "ESPN", "liga": []}
    for nama, kode in LIGA:
        semua = {}
        for kd in kode:
            for tg in tanggal:
                try:
                    for x in map(hasil, _get(BASE.format(kd, tg))):
                        if x and x["tgl"] in boleh:
                            semua[x["id"]] = x
                except Exception as e:
                    print(f"{kd} {tg}: gagal ({e})", file=sys.stderr)
                time.sleep(0.2)
        daftar = sorted(semua.values(), key=lambda x: x["waktu"])[-MAKS:]
        print(f"{nama}: {len(daftar)} hasil", file=sys.stderr)
        if daftar:
            for x in daftar:
                x.pop("id", None)
            data["liga"].append({"nama": nama, "hasil": daftar})
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "bola.json")
