"""Yatay gidenler: son haftalarda alt ve üst sınır arasında gidip gelen hisseler (27.12.2026, kullanıcı isteği: "yatay seviyede giden, trade'e uygun hisse").

Yalnız geçmişi anlatır: karar, plan, giriş ya da hedef ÜRETMEZ. Sınırlar kapanışların en alt ve en üst %5'idir. Bantların yarın da tutacağı ölçülmedi;
destek ve dirençler ölçümde rastgele çizgilerden iyi çıkmadı (RAPOR_40).
"""
from __future__ import annotations

import numpy as np

from kurum.bicim import f, y

PENCERE = (60, 45, 30)                                                          # iş günü; en uzunu tutan yazılır
EN_AZ_GIDIS = 3                                                                 # uçtan uca en az bu kadar gidiş
DAR, GENIS = .05, .25                                                           # bundan dar bant masrafa gider, bundan geniş olan yatay sayılmaz
EGIM = .35                                                                      # dönem boyunca kayma, bant genişliğinin en çok bu kadarı
PAY = .05                                                                       # sınırın bu kadar dışı hâlâ bandın içidir
ALAN = {"gun", "alt", "ust", "gidis"}
NOT = "Bant geçmişi anlatır, yarın da tutacağını göstermez; destek ve dirençler ölçümde rastgele çizgilerden iyi çıkmadı. Bu bir izleme listesidir, alım listesi değildir."


def bant(kapanis) -> dict | None:
    """{gun, alt, ust, gidis} ya da None. kapanis: günlük kapanışlar (eskiden yeniye)."""
    from kurum.veri_motoru import adima_yuvarla
    c0 = np.asarray(kapanis, float)
    for n in PENCERE:
        c = c0[-n:]
        if len(c) < n or not np.isfinite(c).all() or c.min() <= 0:
            continue
        alt, ust = np.quantile(c, .05), np.quantile(c, .95)
        if not DAR <= ust / alt - 1 <= GENIS:
            continue
        k = (c - alt) / (ust - alt)
        uc = [("a" if q <= .25 else "u") for q in k if q <= .25 or q >= .75]
        gidis = sum(p != q for p, q in zip(uc, uc[1:]))
        kayma = abs(np.polyfit(np.arange(n), c, 1)[0]) * (n - 1)
        if gidis >= EN_AZ_GIDIS and kayma <= EGIM * (ust - alt) and -PAY <= k[-1] <= 1 + PAY:
            return dict(gun=n, alt=float(adima_yuvarla(alt, -1)), ust=float(adima_yuvarla(ust, 1)), gidis=int(gidis))
    return None


def yer(fiyat: float, b: dict) -> str:
    """Fiyat bandın neresinde? Alım satım sözü değildir."""
    k = (fiyat - b["alt"]) / (b["ust"] - b["alt"])
    if k < 0 or k > 1:
        return "alt sınırın altına indi" if k < 0 else "üst sınırın üstüne çıktı"
    return "alt sınıra yakın" if k <= .25 else "üst sınıra yakın" if k >= .75 else "ortada"


def satirlar(d: dict | None) -> list[dict]:
    """Listedeki yatay hisseler: önce UZAK DUR olmayanlar, sonra alt sınıra yakından uzağa."""
    l = [z for z in (d or {}).get("kararlar") or [] if z.get("bant")]
    konum = lambda z: (z["fiyat"] - z["bant"]["alt"]) / (z["bant"]["ust"] - z["bant"]["alt"])
    return [dict(kod=z["sembol"].removesuffix(".IS"), fiyat=z["fiyat"], etiket=z["etiket"], yer=yer(z["fiyat"], z["bant"]), **z["bant"]) for z in sorted(l, key=lambda z: (z["etiket"] == "UZAK DUR", konum(z), z["sembol"]))]


def tablo(l: list[dict]) -> list[dict]:
    return [{"Hisse": q["kod"], "Fiyat": f(q["fiyat"]), "Bant": f"{f(q['alt'])}–{f(q['ust'])}", "Şimdi": q["yer"], "Teknik kararı": q["etiket"], "Genişlik": y(q["ust"] / q["alt"] - 1), "Uçtan uca gidiş": f"{q['gun']} günde {q['gidis']}"} for q in l]


def var_mi(d: dict | None) -> bool:
    """Kayıt bu alanı içeriyor mu? Eski kayıtta yoktur; "hiç yatay hisse yok" denmesin."""
    return any("bant" in z for z in (d or {}).get("kararlar") or [])
