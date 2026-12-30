"""Güçlü destekten dönüş: güçlü bir desteğe inmiş, şişmemiş hisse; stopu ve satış yerleri baştan belli (29.12.2026, kullanıcının tarifi: "güçlü desteğe gelmiş oradan dönecek, stop-loss olacak, fazla şişenin desteği çalışmaz").

Ekran ve ölçüm (olcum/destek_donus_testi.py, PLAN.md 65) aynı kodu okur. Ana yöne bakmaz. Yer hep bir gün ÖNCEKİ haritadandır; günün mumu kendi desteğini oluşturamaz. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from kurum import teknik as T
from rejim import hizala

SISME_ORT = .40            # 200 günlük ortalamanın bu kadar üstünde
SISME_GUN, SISME_FARK = 60, .30        # ya da 60 günde endeksten bu kadar fazla yükselmiş
MASRAF = .004


def sisme(x: pd.DataFrame, endeks: pd.Series | None) -> np.ndarray:
    """Her gün: hisse fazla şişmiş mi? Yalnız o güne kadarki kapanışlarla."""
    c, s = x["Close"].to_numpy(float), x["S200"].to_numpy(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        v = c / s - 1 >= SISME_ORT
        if endeks is not None and len(endeks):
            e = hizala(endeks, x.index).to_numpy(float)
            g = lambda q: q / np.r_[np.full(SISME_GUN, np.nan), q[:-SISME_GUN]] - 1
            v = v | (g(c) - g(e) >= SISME_FARK)
    return np.asarray(v, bool)


def plan(x: pd.DataFrame, i: int, esik: float | None = None) -> dict | None:
    """i. günün kapanışında bilinen harita: fiyatın altındaki ilk güçlü destek ve ona kurulan plan (stop ve hedef formülü motorunkiyle aynı) ya da None. esik: bölge puanı; varsayılan "güçlü"."""
    esik = T.ESIK[T.SURUM][2] if esik is None else esik
    dr, ds, _ = T.seviyeler(x, i)
    b = next((z for z in ds if z["puan"] >= esik), None)
    a = float(x["ATR"].iat[i])
    return kur(b, dr, ds, a) if b is not None and np.isfinite(a) and a > 0 else None


def kur(b: dict, dr: list[dict], ds: list[dict], a: float) -> dict:
    """b desteğine kurulan plan. Fiyat oraya inerken üstte kalan destekler artık dirençtir, atlanmaz."""
    g = b["ust"]
    h1, h2, _ = T._hedefler(g, a, sorted([*dr, *(z for z in ds if z["alt"] > g)], key=lambda z: z["alt"]))
    return dict(bolge=b, giris=g, stop=max(min(b["alt"] - .4 * a, g - a), g - 2 * a), h1=h1, h2=h2, atr=a)


def oran(p: dict, giris: float) -> float:
    """Masraf sonrası, iki hedefe yarı yarıya kazanç / risk."""
    m = MASRAF * giris
    return (.5 * (p["h1"] + p["h2"]) - giris - m) / (giris - p["stop"] + m) if giris > p["stop"] else -1.


def dondu(p: dict, m) -> bool:
    """Günün mumu dünkü güçlü desteğe değip yükselişle üstünde kapandı mı? m: Open, Low, Close alanları."""
    return bool(m["Low"] <= p["giris"] < m["Close"] and m["Close"] > m["Open"])


YAKIN, RO = 1.0, 1.5       # ATR: fiyat desteğe bu kadar yakınsa listeye girer; masraf sonrası en az kazanç/risk
ALAN = {"hal", "sis", "giris", "en_cok", "stop", "h1", "h2", "oran", "uzak"}


def en_cok(p: dict) -> float:
    """Kazanç / risk oranının RO'nun altına inmediği en yüksek alış fiyatı."""
    return (.5 * (p["h1"] + p["h2"]) + RO * p["stop"]) / ((1 + MASRAF) * (1 + RO))


def bugun(x: pd.DataFrame, endeks: pd.Series | None) -> dict | None:
    """Son günün hali. hal: dondu (dünkü güçlü desteğe değip yükselişle kapandı) / yakin (güçlü desteğe YAKIN ATR içinde) / None (yakında güçlü destek yok, kazanç yeri dar ya da hisse şişmiş). Fiyatlar fiyat adımına yuvarlanır."""
    from kurum.veri_motoru import adima_yuvarla as yuv
    i, c = len(x) - 1, float(x["Close"].iloc[-1])
    sis, dun, p = bool(sisme(x, endeks)[-1]), plan(x, i - 1), plan(x, i)
    hal = None
    if dun and dondu(dun, x.iloc[i]) and oran(dun, c) >= RO:
        hal, p = "dondu", dun
    elif p and c - p["giris"] <= YAKIN * p["atr"] and oran(p, p["giris"]) >= RO:
        hal = "yakin"
    if hal is None:
        return dict(hal=None, sis=sis)
    q = dict(giris=yuv(p["giris"]), stop=yuv(p["stop"], -1), h1=yuv(p["h1"], -1), h2=yuv(p["h2"], -1))
    q["en_cok"] = max(q["giris"], yuv(en_cok(q), -1))
    ilk = (q["h1"] - q["giris"] * (1 + MASRAF)) / (q["giris"] * (1 + MASRAF) - q["stop"])
    if oran(q, q["giris"]) < RO or ilk < 1:                                      # ilk satışın kazancı stoptaki kayıptan küçükse plan sayılmaz (BIMAS 29.12.2026: 399,75'ten al, 404'te sat, stop 389,50)
        hal = None
    return dict(hal=None if sis else hal, sis=sis, **q, oran=round(oran(q, q["giris"]), 2), uzak=round(q["giris"] / c - 1, 4))


def satirlar(d: dict | None) -> list[dict]:
    """Listedeki hisseler: önce destekten dönenler, sonra yakın olanlar; yakından uzağa. Hisse kartı aynı desteğe motorun planını yazıyorsa fiyatlar o planındır, başka bir plan yazıyorsa hisse burada çıkmaz
    (TOASO 30.12.2026: ana sayfa "en çok 293,75", kart "en çok 296,75" diyordu)."""
    l = []
    for z in (d or {}).get("kararlar") or []:
        g = z.get("guclu") or {}
        if not g.get("hal"):
            continue
        pl = [p for p in z.get("planlar") or [] if (p["geldi"] or p["yakin"]) and p["h1"] > z["fiyat"]]
        ayni = next((p for p in pl if p["kod"] != "yukari" and abs(p["tetik"] / g["giris"] - 1) < .003), None)
        if pl and not ayni:
            continue
        if ayni:
            g = {**g, "giris": ayni["tetik"], "en_cok": ayni["ust"], "stop": ayni["stop"], "h1": ayni["h1"], "h2": ayni["h2"], "oran": ayni.get("oran") or g["oran"]}
        l.append(dict(kod=z["sembol"].removesuffix(".IS"), fiyat=z["fiyat"], etiket=z["etiket"], **g))
    return sorted(l, key=lambda q: (q["hal"] != "dondu", abs(q["uzak"]), q["kod"]))


def bugunku(l: list[dict], gun: str, oku) -> list[dict]:
    """Seansta: satırın fiyatı bugünkü olur; stopa değen ya da destekten uzaklaşan satır düşer (30.12.2026: TOASO 301,75'teyken listede 297,25 ve "desteğine yakın" yazıyordu). oku: veri.canli_gun."""
    from datetime import date

    from kurum import anlam
    from kurum.risk import UZAK_YUZDE
    out = []
    for q in l:
        try:
            c = oku(q["kod"] + ".IS")
        except Exception:
            c = None
        if c and c.get("an") is not None and c["gun"] > date.fromisoformat(gun) and c["Close"] > 0:
            if c["Low"] <= q["stop"] or q["hal"] == "dondu" and anlam.geldi_hali(q["stop"], q["en_cok"], q["h1"], c["Open"], c["High"], c["Low"]) or q["hal"] != "dondu" and c["Close"] / q["giris"] - 1 > UZAK_YUZDE / 2:
                continue
            q = {**q, "fiyat": c["Close"], "uzak": q["giris"] / c["Close"] - 1}
        out.append(q)
    return out


def sismis(d: dict | None) -> list[str]:
    return sorted(z["sembol"].removesuffix(".IS") for z in (d or {}).get("kararlar") or [] if (z.get("guclu") or {}).get("sis"))


def var_mi(d: dict | None) -> bool:
    return any(z.get("guclu") for z in (d or {}).get("kararlar") or [])


def gecmis() -> str:
    """Kuralın geçmiş sonucu, ölçüm dosyasından (RAPOR_56, T28)."""
    from kurum import olasilik
    from kurum.bicim import y
    r = olasilik.destek_donus_sinavi()
    if not r:
        return "Bu kural geçmişte sınanmadı."
    q = [r["donus"]["guclu"][k] for k in ("gelistirme", "dogrulama", "son_sinav")]
    k = sorted(round(10 * v["kazanan"]) for v in q)
    return (f"Geçmişte böyle 10 alımın {k[0]}{'' if k[0] == k[-1] else '–' + str(k[-1])} tanesi kazandırdı. İşlem başına sonuç: 2018–2023 {y(q[0]['ort'], 1, True)}, 2024–2025 {y(q[1]['ort'], 1, True)}, son bir yıl {y(q[2]['ort'], 1, True)}"
            + ("; üçünde de borsanın gerisinde." if all(v["fazla"] < 0 for v in q) else "."))


def trade_gecmisi() -> str:
    """Listede iki ayrı plan var; her birinin geçmişi kendi ölçümünden: şartı gelen motor planı RAPOR_39 (T3), güçlü destekten dönüş RAPOR_56 (T28)."""
    from kurum import olasilik
    def pay(l):
        k = sorted(round(10 * v) for v in l)
        return f"{k[0]}{'' if k[0] == k[-1] else '–' + str(k[-1])}"
    d3 = ("gelistirme", "dogrulama", "son_sinav")
    m, g = olasilik.sonuc().get("t3", {}).get("donemler"), olasilik.destek_donus_sinavi().get("donus", {}).get("guclu")
    if not m or not g:
        return "Bu planların geçmiş sonucu okunamadı."
    return (f"Geçmişte şartı gelen 10 plandan {pay(m[k]['AL']['isabet'] for k in d3)} tanesi, güçlü destekten dönen 10 alımdan {pay(g[k]['kazanan'] for k in d3)} tanesi kazandırdı. "
            + ("İkisi de sınavı geçemedi: izleme listesidir." if not olasilik.kural_gecti("al") and olasilik.destek_donus_sinavi()["donus"]["hukum"] == "GEÇMEDİ" else "Alım listesi değildir."))
