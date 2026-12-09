"""Ambil berita jalan/jembatan/bencana Sumsel dari Google News RSS dan tulis news.json
untuk pita berita di halaman CCTV. Kata kunci & penyaring sama dengan aplikasi cctvpalembang/news.
Hanya pustaka standar Python."""
import json, re, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

JENIS = ["Jalan Rusak", "Jalan Lubang", "Jembatan Rusak", "Banjir", "Longsor", "Kecelakaan",
         "Kemacetan", "Lubang Jalan", "Jalan Bergelombang", "Jalan Amblas", "Jalan Hancur", "Tabrakan"]
LOKASI = ["Sumsel", "Sumatera Selatan", "Banyuasin", "Pangkalan Balai", "Empat Lawang", "Lahat",
          "Muara Enim", "Sekayu", "Musi Banyuasin", "Muara Beliti", "Musi Rawas", "Musi Rawas Utara", "Ogan Ilir",
          "Indralaya", "Ogan Komering Ilir", "Kayu Agung", "Ogan Komering Ulu", "OKU", "Baturaja",
          "Ogan Komering Ulu Selatan", "OKU Selatan", "Ogan Komering Ulu Timur", "OKU Timur", "Martapura",
          "Penukal Abab Lematang Ilir", "PALI", "Palembang", "Lubuklinggau", "Pagar Alam", "Prabumulih"]
KHUSUS = ["Jalan Tol Palembang Betung", "Jalan Tol Kayuagung Palembang", "Jalan Tol Indralaya Prabumulih",
          "Jalan Tol Palembang Indralaya", "BBPJN Sumsel", "Jembatan Ampera", "Jembatan Musi"]
LOKASI_SUMSEL = ["sumsel", "sumatera selatan", "sumatra selatan", "palembang", "banyuasin", "musi banyuasin", "muba",
                 "sekayu", "betung", "lubuklinggau", "lubuk linggau", "musi rawas", "muratara", "muara enim", "muaraenim",
                 "baturaja", "ogan komering ulu", "oku", "martapura", "muaradua", "prabumulih", "ogan ilir", "indralaya",
                 "inderalaya", "ogan komering ilir", "oki", "kayuagung", "kayu agung", "pagar alam", "pagaralam", "lahat",
                 "empat lawang", "pali", "penukal abab", "pendopo", "ampera", "bayung lencir", "pematang panggang",
                 "kertapati", "jakabaring", "plaju", "gandus", "sungai lilin", "tanjung api api", "bbpjn"]
MEDIA_SUMSEL = ["sumsel", "palembang", "sumeks", "sripoku", "palpres", "linggaupos", "beritamusi",
                "sumselupdate", "sumselterkini", "sumselpost", "detiksumbagsel"]
TOPIK = ["jalan", "jembatan", "banjir", "longsor", "kecelakaan", "laka", "tabrak", "ditabrak", "menabrak",
         "macet", "kemacetan", "tol", "lubang", "berlubang", "rusak", "genangan", "amblas", "ambles", "putus",
         "bbpjn", "balai besar", "preservasi", "aspal", "ruas", "terguling", "terbalik", "tergenang",
         "tabrakan", "bergelombang", "hancur", "longsoran", "kebanjiran", "kepadatan", "padat", "mogok", "jalintim",
         "jalinsum", "laka lantas", "kecelakaan lalu lintas"]
HARI, MAKS = 3, 40
# Feed RSS tambahan (mis. halaman Facebook lewat FetchRSS, paket gratis: 5 postingan, update 24 jam).
# Postingan dari feed ini disaring dengan kata kunci TOPIK (jalan rusak, macet, kecelakaan, dll), dibatasi HARI terakhir.
FEED_TAMBAHAN = [
    ("Satlantas Polres Banyuasin (FB)", "https://fetchrss.com/feed/1xb8jC9OE1j81xb8iM6qh9BK.rss"),
    ("", "https://rss.app/r/feed/1kI268bWEePyfA0S"),   # nama sumber diambil dari judul feed
    ("", "https://rss.app/r/feed/gerdj0rLv8IwjEdy"),
]


def q(t):
    return '"%s"' % t if " " in t else t


def queries():
    jen = "(" + " OR ".join(q(j) for j in JENIS) + ")"
    for i in range(0, len(LOKASI), 8):
        yield jen + " (" + " OR ".join(q(l) for l in LOKASI[i:i + 8]) + ")"
    yield "(" + " OR ".join(q(k) for k in KHUSUS) + ")"


def ada(teks, kata):
    return any(re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", teks) for k in kata)


def norm(t):
    return re.sub(r"[^a-z0-9 ]", "", t.lower())[:70]


def parse(xml_bytes):
    out = []
    for it in ET.fromstring(xml_bytes).iter("item"):
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3].strip()
        try:
            ts = parsedate_to_datetime(it.findtext("pubDate") or "").timestamp()
        except Exception:
            ts = 0
        out.append({"title": title, "link": (it.findtext("link") or "").strip(), "source": src, "ts": ts})
    return out


def blokir():
    import os
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "berita_blokir.txt"), encoding="utf-8") as f:
            return [norm(x) for x in f if x.strip() and not x.lstrip().startswith("#")]
    except OSError:
        return []


BLOKIR = []


def basi(b):
    """Berita lama: ada di daftar blokir, atau judul/link menyebut tahun sebelum tahun ini."""
    judul = re.sub(r"[^a-z0-9 ]", "", b["title"].lower())
    if any(k and k in judul for k in BLOKIR):
        return True
    th = time.gmtime().tm_year
    return any(2000 <= int(y) < th for y in re.findall(r"(?<!\d)(20\d\d)(?!\d)", b["title"] + " " + b["link"]))


def judul_feed(it):
    """Judul postingan Facebook: ambil teks judul, atau deskripsi tanpa HTML; buang teks iklan FetchRSS; pendekkan."""
    t = (it.findtext("title") or "").strip()
    d = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", it.findtext("description") or "")).strip()
    d = re.sub(r"\(?Feed generated with FetchRSS\)?|Generated with FetchRSS.*", "", d, flags=re.I).strip()
    # judul FetchRSS untuk Facebook sering terpotong atau umum ("Photos from ... post"); pakai teks lengkap postingan
    if d and (re.match(r"(photos?|videos?|posts?) from ", t, re.I) or len(d) > len(t)):
        t = d
    t = re.sub(r"\(?Feed generated with FetchRSS\)?|Generated with FetchRSS.*", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= 160 else t[:157].rsplit(" ", 1)[0] + "…"


def ambil_tambahan():
    out = []
    for nama, url in FEED_TAMBAHAN:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pita-berita-cctv)"})
            isi = urllib.request.urlopen(req, timeout=30).read()
            try:
                akar = ET.fromstring(isi)
            except ET.ParseError:
                # halaman pembaca rss.app (HTML): cari alamat feed XML di dalamnya
                h = isi.decode("utf-8", "replace")
                m = re.search(r"https://rss\.app/feeds/[\w]+\.xml", h)
                print(url, "bukan XML; judul halaman:", (re.search(r"<title>(.*?)</title>", h, re.S) or [None, "?"])[1][:80],
                      "; feed ditemukan:", m.group(0) if m else None,
                      "; link rss.app:", sorted(set(re.findall(r"https://rss\.app/[\w/.-]+", h)))[:15], file=sys.stderr)
                if not m:
                    raise
                req = urllib.request.Request(m.group(0), headers={"User-Agent": "Mozilla/5.0 (pita-berita-cctv)"})
                akar = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
            if not nama:
                nama = re.sub(r"\s+", " ", akar.findtext("channel/title") or "Feed").strip()[:60]
            n0 = len(out)
            for it in akar.iter("item"):
                try:
                    ts = parsedate_to_datetime(it.findtext("pubDate") or "").timestamp()
                except Exception:
                    ts = 0
                t = judul_feed(it)
                if t:
                    out.append({"title": t, "link": (it.findtext("link") or "").strip(), "source": nama, "ts": ts, "pasti": True})
            print(nama, "->", len(out) - n0, "postingan:", [o["title"][:80] for o in out[n0:]], file=sys.stderr)
        except Exception as e:
            print(nama or url, "gagal:", e, file=sys.stderr)
    return out


def relevan(b):
    if b.get("pasti"):  # feed akun Banyuasin: lokasi sudah pasti, cukup cek topik
        return not basi(b) and ada(b["title"].lower(), TOPIK)
    t = b["title"].lower()
    if basi(b):
        return False
    return ada(t, TOPIK) and (ada(t, LOKASI_SUMSEL) or any(m in b["source"].lower().replace(" ", "") for m in MEDIA_SUMSEL))


def main(out_path):
    global BLOKIR
    BLOKIR = blokir()
    semua, gagal = [], 0
    for qs in queries():
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": qs + " when:%dd" % HARI, "hl": "id", "gl": "ID", "ceid": "ID:id"})
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pita-berita-cctv)"})
            semua += parse(urllib.request.urlopen(req, timeout=30).read())
        except Exception as e:
            gagal += 1
            print("gagal:", e, file=sys.stderr)
        time.sleep(1)
    semua += ambil_tambahan()
    batas = time.time() - HARI * 86400
    lihat, hasil = set(), []
    for b in sorted(semua, key=lambda b: -b["ts"]):
        k = norm(b["title"])[:50]
        if not b["title"] or k in lihat or (b["link"] and b["link"] in lihat) or b["ts"] < batas or not relevan(b):
            continue
        lihat.add(k)
        if b["link"]:
            lihat.add(b["link"])
        hasil.append({"title": b["title"], "link": b["link"], "source": b["source"],
                      "published": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(b["ts"]))})
    if not hasil and gagal:
        sys.exit("semua permintaan gagal; news.json tidak diubah")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "items": hasil[:MAKS]},
                  f, ensure_ascii=False, indent=1)
    print(len(hasil[:MAKS]), "berita ditulis")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "news.json")
