"""KURUM motorunun tam taraması: her hissede analizi, yorumu ve grafiği üretir, çelişki ve hata arar. Sonuç: sorun listesi (boş olmalı).

python -m olcum.kurum_tarama            BIST 50, bugün
python -m olcum.kurum_tarama --gecmis   ayrıca her hissede geçmişten 12 gün (kesilmiş veriyle)
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from kurum import anlatim, grafik, islem_plani, kilit, kutu, motor, saglama, sorular, temel, temel_yorum, uzun, yorum
from kurum.veri_motoru import adima_yuvarla

SAYI = re.compile(r"(?<![\w,.%−+-])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)(?![\w%.,]*\d)")
YASAK = ("None", "garanti", "kesin kazan", "mutlaka", "kesinlikle yüksel", "kurumlar alıyor", "[]", "{", "}")


def _sayi(m: str) -> float:
    return float(m.replace(".", "").replace(",", "."))


def fiyatlar(a: dict) -> set[float]:
    """Motorun nesnesindeki bütün fiyatlar (yorum yalnız bunları yazabilir)."""
    o, sv, sn = a["okuma"], a["seviyeler"], a["senaryo"]
    s = {a["fiyat"], *o["ort"].values()}
    for b in sv["direnc"] + sv["destek"]:
        s |= {b["alt"], b["ust"]}
    for p in (sn["kirilim"], sn["cekilme"], sn.get("yakin"), a["karar"]["plan"]):
        if p:
            s |= {p[k] for k in ("tetik", "giris", "giris_ust", "stop", "h1", "h2", "h3") if p.get(k) is not None}
    if sn.get("yakin"):
        s |= set(sn["yakin"]["bolge"].values())
    if a.get("yeni_taban"):
        s |= {a["yeni_taban"][k] for k in ("alt", "ust")}
    for q in (a["birincil"], a["ikincil"]):
        if q:
            s |= {q["tetik"], *q["hedef"], *([q["iptal"]] if q["iptal"] is not None else [])}
    if sn["asagi"]:
        s.add(sn["asagi"]["kayip"])
    if a["gecersizlik"]:
        s.add(a["gecersizlik"]["fiyat"])
        s |= {a["gecersizlik"]["kalkar"]} - {None}                                # uyarının kalktığı fiyat da motorundur (JNJ 160,59, BRSAN 385,50)
    for d in ("gunluk", "haftalik"):
        s |= {e["seviye"] for e in a["yapi"][d]["olaylar"]} | {z["fiyat"] for z in a["yapi"][d]["dizi"]}
        if a["yapi"][d]["olusan"]:
            s.add(a["yapi"][d]["olusan"]["fiyat"])
    s |= {q[k] for q in a["formasyon"] for k in ("boyun", "hedef") if q[k]}
    s |= {q["fiyat"] for y in ("ust", "alt") for q in a["likidite"][y]} | ({a["likidite"]["supurme"]["fiyat"]} if a["likidite"]["supurme"] else set())
    for b in a["bant"].values():
        s |= set(b)
    s = {float(v) for v in s if v is not None and np.isfinite(v)}
    return s | {adima_yuvarla(v, y) for v in s for y in (-1, 0, 1)}


def denetle(a: dict) -> list[str]:
    if not a["gecerli"]:
        return [] if yorum.kisa(a) and not yorum.ayrinti(a) else ["yetersiz veride yorum üretildi"]
    out, f, o, sv, sn, k = [], a["fiyat"], a["okuma"], a["seviyeler"], a["senaryo"], a["karar"]
    ekle = lambda kosul, m: out.append(m) if kosul else None
    ekle(a["hatalar"], f"modül hatası {a['hatalar']}")
    dr, ds = sv["direnc"], sv["destek"]
    ekle(any(b["alt"] > b["ust"] for b in dr + ds), "bölge ters")
    ekle(any(x["ust"] > y["alt"] for x, y in zip(dr, dr[1:])), "dirençler sırasız ya da iç içe")
    ekle(any(x["alt"] < y["ust"] for x, y in zip(ds, ds[1:])), "destekler sırasız ya da iç içe")
    ekle(dr and dr[0]["ust"] <= f, "direnç fiyatın altında")
    ekle(ds and ds[0]["alt"] > f + 1e-6, "destek fiyatın üstünde")
    ekle(dr and ds and ds[0]["ust"] > dr[0]["alt"], "destek ile direnç çakışıyor")
    ekle(any(b["ust"] - b["alt"] > 1.6 * o["atr"] for b in dr + ds), "bölge gereksiz geniş")
    ekle(any(abs(adima_yuvarla(v) - v) > 1e-6 for b in dr + ds for v in (b["alt"], b["ust"])), "seviye fiyat adımına uymuyor")
    for ad in ("kirilim", "cekilme", "yakin"):
        p = sn.get(ad)
        if not p:
            continue
        ekle(not p["stop"] < p["tetik"] <= p["h1"] <= p["h2"] or (p["uygun"] and p["giris"] >= p["h1"]), f"{ad}: stop/giriş/hedef sırası bozuk {p['stop']}/{p['tetik']}/{p['h1']}/{p['h2']}")
        ekle(p.get("h3") is not None and p["h3"] <= p["h2"], f"{ad}: üçüncü hedef ikinciden yakın")
        g = p["giris"]
        m = p["masraf"] * g
        ro = (.5 * (p["h1"] + p["h2"]) - g - m) / (g - p["stop"] + m)
        ekle(abs(ro - p["ro"]) > .12, f"{ad}: kazanç/risk yanlış {ro:.2f} / {p['ro']:.2f}")
        ekle(p["uygun"] and p["ro"] < 1.5 - 1e-9, f"{ad}: dar oran uygun denmiş")
        ekle((g - p["stop"]) > 4 * o["atr"], f"{ad}: stop çok uzak")
        ekle(p["lot"] and p["en_cok_kayip"] > .0105 * a["sermaye"], f"{ad}: kayıp %1'i aşıyor")
        ekle(p["lot"] and p["lot"] * g > .205 * a["sermaye"], f"{ad}: pozisyon %20'yi aşıyor")
    ekle(sn["kirilim"] and sn["kirilim"]["tetik"] < f and k["kod"] != "yukari", "kırılım tetiği fiyatın altında")
    ekle(a["karar"]["karar"] == "AL" and (not sn["cekilme"] or not sn["cekilme"].get("calisti")), "çalışan plan ekranda yok")
    ekle(sn["kirilim"] and sn["kirilim"]["tetik"] <= f, "kırılım fiyatı bugünkü fiyatın altında")
    ekle(sn["cekilme"] and sn["cekilme"]["tetik"] > f * 1.0005, "geri çekilme yeri fiyatın üstünde")
    ge = a["gecersizlik"]
    ekle(ge and (f - ge["fiyat"]) * -ge["yon"] <= 0, "geçersizlik fiyatı yanlış yanda")
    ekle(sn["asagi"] and sn["asagi"]["kayip"] > f, "bozulma fiyatı fiyatın üstünde")
    ekle(sn["asagi"] and sn["asagi"]["sonraki"] and sn["asagi"]["sonraki"]["ust"] >= sn["asagi"]["kayip"], "sonraki destek bozulma fiyatının üstünde")
    ekle(k["etiket"] == "AL" and not k["kanitli"], "sınavı geçmeyen kural AL dedi")
    ekle(k["karar"] == "AL" and o["ana"] < 1, "ana yön yukarı değilken AL")
    if sn["once"]:
        ekle(abs(sn["once"]["ust"] + sn["once"]["alt"] + sn["once"]["hic"] - 1) > .01, "olasılıklar 1 etmiyor")
    for q in saglama.kontrol(a):
        ekle(not q["tamam"], f"kontrol listesi: {q['ad']}")
    ks, ay = yorum.kisa(a), yorum.ayrinti(a)
    n = yorum._kelime(ks)
    ekle(not (38 if a["pazar"] in ("bist", "abd") else 30) <= n <= 58, f"kısa yorum {n} kelime")
    ekle("yatırım tavsiyesi değildir" not in ay[-1]["kanit"].lower(), "uyarı cümlesi yok")
    ay = [q for q in ay if q["baslik"] not in ("Temettü", "Yakın geri çekilme planı")]       # yalnız varsa çıkan ek bölümler
    ekle(len(ay) != 16, f"ayrıntıda {len(ay)} bölüm var: " + ",".join(q["baslik"] for q in ay) if len(ay) < 16 else f"{len(ay)} bölüm")
    ta = ks + " " + " ".join(q["metin"] + " " + q["kanit"] for q in ay)
    ekle(re.search(r"(?<!\w)[−%]*(nan|inf)(?!\w)", ta), "metinde boş sayı (nan)")
    for w in YASAK:
        ekle(w in ta, f"yasak ifade: {w}")
    ekle(re.search(r"\d\.\d(?!\d\d)", re.sub(r"(?<![\d.])\d{1,3}(?:\.\d{3})+(?![\d.]*\d)|\d\d\.\d\d(\.\d+)?", "", ta)), "noktalı ondalık yazım")
    cum = [c.strip() for q in ay for c in re.split(r"(?<=[.])\s+(?=[A-ZÇĞİÖŞÜ0-9])", q["metin"]) if len(c) > 45]
    for c, m in collections.Counter(cum).items():
        ekle(m > 1, f"tekrar eden cümle: {c[:60]}")
    fy = fiyatlar(a)
    for m in SAYI.findall(re.sub(r"\d\d\.\d\d(?!\d)|\d+ gün(?:lük|dür|de|ün)", "", ks)):
        v = _sayi(m)
        if v > .25 * f and v < 4 * f and v > 60:
            ekle(not any(abs(v - q) < .006 for q in fy), f"kısa yorumda motorda olmayan fiyat {m}")
    an = " ".join(anlatim.anlat(a))
    nk = yorum._kelime(an)
    ekle(not 80 <= nk <= 200 + 15 * bool(sn.get("yakin")) + 15 * bool(a.get("yeni_taban")), f"anlatım {nk} kelime")
    ekle(re.search(r"(?<!\w)[−%]*(nan|inf|None)(?!\w)|  |\.\.| ,", an), "anlatımda bozuk yazı")
    for m in SAYI.findall(re.sub(r"\d+ gün(?:lük|dür|de|ün)|%[−+]?[\d,]+", "", an)):
        v = _sayi(m)
        if v > .25 * f and v < 4 * f and v > 60:
            ekle(not any(abs(v - q) < .006 for q in fy), f"anlatımda motorda olmayan fiyat {m}")
    ekle(k["karar"] == "UZAK DUR" and "alım yeri çalıştı" in an, "anlatım uzak dur ile çelişiyor")
    ekle(len(anlatim.zincir(a)) != 14, "karar zinciri eksik")
    ekle(k["karar"] == "UZAK DUR" and "alım yeri" in ks, "uzak dur derken alım yeri öneriyor")
    ekle(a["rejim"]["kod"] == "guclu_yukselis" and k["karar"] == "UZAK DUR" and "ana yön" in k["neden"], "güçlü yükseliş ile ana yön aşağı çelişkisi")
    ekle(o["ana"] > 0 and a["rejim"]["kod"] in ("guclu_dusus", "zayif_dusus", "tepki"), "ana yön yukarı, koşul düşüş")
    ekle(o["ana"] < 0 and a["rejim"]["kod"] in ("guclu_yukselis", "zayif_yukselis", "duzeltme"), "ana yön aşağı, koşul yükseliş")
    yorum.oz(a), anlatim.oz(a), kutu.aralik(a), sorular.cevaplar(a), islem_plani.adimlar(a), islem_plani.dikkat(a), uzun.satirlar(a), kilit.satirlar(a), kutu.satirlar(a), kutu.sebep(a), kutu.sebep_kutusu(a), kutu.kisaca(a), kutu.trade(a), kutu.trade_kartlari(a), kutu.al_sat_aralik(a), kutu.kirilim(a), kutu.elinde(a)
    for q in a.get("cumle_hatasi", []):                                           # denetçinin ekrandan attığı cümleler (kurum/cumle.py)
        out.append(f"ham fiyatla uyuşmayan cümle ({q['kural']}): {q['cumle'][:140]}")
    try:
        h = grafik.html(a)
        ekle("NaN" in h.split("const D=")[1].split(",YUK=")[0], "grafikte NaN")
    except Exception as e:
        out.append(f"grafik üretilemedi: {type(e).__name__} {e}")
    return out


def main():
    import yfinance as yf
    from analiz_motoru import bist50
    from kurum import canli
    L = bist50()
    if "--genis" in sys.argv:                                                      # ölçümdeki son likit-100 listesi
        f = json.loads((Path(__file__).parent / "onbellek_temel" / "likit100.json").read_text(encoding="utf-8"))
        L = sorted(set(L) | set(f[max(f)]))
    ob = os.environ.get("KURUM_TARAMA_VERI")                                      # aynı veriyle yeniden tarama (düzeltme döngüsü)
    if ob and os.path.exists(ob):
        d = pd.read_pickle(ob)
    else:
        d = yf.download(L + ["XU100.IS"], period="5y", auto_adjust=False, group_by="ticker", threads=True, progress=False)
        if ob:
            d.to_pickle(ob)
    v = {s: d[s].dropna(subset=["Close"]) for s in L + ["XU100.IS"] if s in d.columns.get_level_values(0)}
    e = v.pop("XU100.IS")
    ev = {s: x for s, x in v.items() if len(x)}
    dz = {s: canli.duzeltilmis(x) for s, x in ev.items()}                         # göreli güç uygulamadaki gibi temettüsü düzeltilmiş fiyatla (TOASO 25.12.2026: tarama UZAK DUR, uygulama BEKLE diyordu)
    guc, gen = canli.guc_puanlari(dz, e), canli.genislik(dz)
    gecmis, say, sor, ozet = "--gecmis" in sys.argv, 0, collections.defaultdict(list), collections.Counter()
    rng = np.random.default_rng(7)
    for s, x in ev.items():
        kes = [len(x)] + (sorted(rng.choice(np.arange(320, len(x) - 1), 12, replace=False)) if gecmis and len(x) > 400 else [])
        for n in kes:
            t = x.index[n - 1]
            try:
                a = motor.analiz(x.iloc[:n], e[e.index <= t], None, {"guc": guc.get(s)}, s, sektor_kapanis={q: z[z.index <= t] for q, z in canli.sektor_kapanis(s, dz).items()}, genislik=gen,
                                 simdi=None if n == len(x) else pd.Timestamp(t).to_pydatetime().replace(hour=20, tzinfo=None))
                r = denetle(a)
            except Exception as h:
                import traceback
                r = [f"ÇÖKTÜ {type(h).__name__}: {h} @ {traceback.extract_tb(h.__traceback__)[-1].name}:{traceback.extract_tb(h.__traceback__)[-1].lineno}"]
                a = None
            say += 1
            for m in r:
                sor[re.sub(r"[\d.,/]+", "#", m)].append(f"{s} {t:%Y-%m-%d} {m}")
            if a and n == len(x):
                ozet[a["karar"]["etiket"]] += 1
                if "--yaz" in sys.argv:
                    print(f"{s} [{a['karar']['etiket']}] {yorum.kisa(a) if a['gecerli'] else ''}\n")
        try:
            tm = temel.analiz(s, float(x["Close"].iloc[-1]))
            if tm:
                mt = temel_yorum.kisa(tm) + " ".join(b["metin"] for b in temel_yorum.bolumler(tm))
                if re.search(r"(?<!\w)[−%]*(nan|inf|None)(?!\w)", mt):
                    sor["temel: boş sayı"].append(s)
                if "--yaz" in sys.argv:
                    print("   TEMEL", temel_yorum.kisa(tm), "\n")
            else:
                ozet["temel verisi olmayan"] += 1
        except Exception as h:
            sor["temel çöktü"].append(f"{s} {type(h).__name__} {h}")
    print("denetlenen analiz", say, dict(ozet), "| sorun türü", len(sor))
    for m, l in sorted(sor.items(), key=lambda z: -len(z[1])):
        print(f"{len(l):4d}  {m}   örn: {l[:2]}")
    return sor


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
