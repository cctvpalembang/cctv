#!/usr/bin/env python3
"""Hasil pertandingan sepak bola terakhir (Liga Italia, Inggris, Spanyol, antar negara) -> bola.json.
Sumber: API scoreboard publik ESPN (tanpa kunci). Per liga diambil pekan/hari pertandingan terakhir yang sudah selesai."""
import json, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

API = "https://site.api.espn.com/apis/site/v2/sports/soccer/{}/scoreboard?dates={}-{}"
BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{}/scoreboard?dates={}"
LIGA = [
    ("Liga Italia", ["ita.1"], 14),
    ("Liga Inggris", ["eng.1"], 14),
    ("Liga Spanyol", ["esp.1"], 14),
    ("Antar negara", ["fifa.friendly", "fifa.world", "uefa.nations", "fifa.worldq.uefa", "fifa.worldq.afc",
                      "aff.championship", "caf.nations"], 30),
]
MAKS = 10
WIB = timezone(timedelta(hours=7))


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (cctv-palembang)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("events", [])


def ambil(kode, hari):
    akhir = datetime.now(timezone.utc) + timedelta(days=1)
    awal = akhir - timedelta(days=hari)
    try:  # rentang tanggal sekaligus
        return _get(API.format(kode, awal.strftime("%Y%m%d"), akhir.strftime("%Y%m%d")))
    except Exception as e:
        print(f"{kode}: rentang gagal ({e}), coba per hari", file=sys.stderr)
    evs = []  # cadangan: per hari mundur, berhenti setelah ketemu hari dengan laga selesai
    for d in range(hari + 1):
        tg = (akhir - timedelta(days=d)).strftime("%Y%m%d")
        try:
            e = _get(BASE.format(kode, tg))
        except Exception:
            continue
        evs += e
        if any(x.get("status", {}).get("type", {}).get("completed") for x in e) and d >= 1:
            # ambil juga 3 hari sebelumnya supaya satu pekan lengkap
            for d2 in range(d + 1, min(d + 4, hari + 1)):
                try:
                    evs += _get(BASE.format(kode, (akhir - timedelta(days=d2)).strftime("%Y%m%d")))
                except Exception:
                    pass
            break
        time.sleep(0.2)
    return evs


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
    return {"waktu": t.isoformat(), "tgl": t.strftime("%d/%m"), "kandang": nm(h), "tandang": nm(a),
            "skor": f"{h.get('score', '?')}-{a.get('score', '?')}"}


def main(out):
    data = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sumber": "ESPN", "liga": []}
    for nama, kode, hari in LIGA:
        semua = []
        for kd in kode:
            try:
                evs = ambil(kd, hari)
                print(f"{kd}: {len(evs)} event", (json.dumps(evs[0])[:600] if evs else ""), file=sys.stderr)
                semua += [x for x in map(hasil, evs) if x]
            except Exception as e:
                print(f"{kd}: gagal ({e})", file=sys.stderr)
            time.sleep(0.3)
        if not semua:
            print(f"{nama}: tidak ada hasil", file=sys.stderr)
            continue
        semua.sort(key=lambda x: x["waktu"], reverse=True)
        # "pekan terakhir": pertandingan dalam 4 hari sebelum laga selesai terakhir
        batas = datetime.fromisoformat(semua[0]["waktu"]) - timedelta(days=4)
        terakhir = [x for x in semua if datetime.fromisoformat(x["waktu"]) >= batas][:MAKS]
        terakhir.sort(key=lambda x: x["waktu"])
        data["liga"].append({"nama": nama, "hasil": terakhir})
        print(f"{nama}: {len(terakhir)} hasil", file=sys.stderr)
    if not data["liga"]:
        print("tidak ada data, bola.json tidak diubah", file=sys.stderr)
        return
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "bola.json")
