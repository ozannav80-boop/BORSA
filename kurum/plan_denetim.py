"""Plan kontrolü: her plana işlem öncesi sorulan on soru. Yeni fiyat, puan ya da karar ÜRETMEZ; planın zayıf yanını sayıyla söyler.

Maddeler sayılıp "şu kadar yeşil" denmez: benzer bir liste geçmiş sınavı geçmedi (RAPOR_37). Hesapların hepsi tests/test_plan_denetim.py'de ham fiyattan ayrıca yapılır.
Birimler: lot sayıları hisse adedi, tutarlar piyasanın para birimi.
"""
from __future__ import annotations

from datetime import date

import numpy as np

from kurum import pazar
from kurum.bicim import adet, bolge, f, oran, s, y
from kurum.pazar import fiyat_adimi, net_getiri
from kurum.teknik import HACIM_KAT
from olcum.maliyet import KOMISYON

SURE = 20
HACIM_PAYI = 0.01             # adet, günlük olağan işlemin bu payını geçerse emir fiyatı oynatabilir
STOP_ATR = 1.5                # stop bundan yakınsa sıradan bir dalgada çalışabilir; daha geniş stop geçmişte sonucu iyileştirmedi (RAPOR_46), o yüzden yalnız söylenir
KOTU_PAY = 0.03               # kötü günde paranın bundan çoğu giderse uyarı


def buyuk(v: float) -> str:
    """12.608.413 -> "12,6 milyon"; küçük sayı olduğu gibi."""
    return f"{s(v / 1e9)} milyar" if v >= 1e9 else f"{s(v / 1e6)} milyon" if v >= 1e6 else adet(round(v))


def ilk_engel(a: dict, p: dict) -> dict | None:
    """Girişin üstündeki ilk direnç (zayıf da olsa), ilk satış yerinden önceyse."""
    return next((b for b in a["seviyeler"]["direnc"] if p["giris"] < b["alt"] < p["h1"] - 1e-9), None)


def engel_orani(p: dict, fiyat: float) -> float:
    """Bütün adet bu fiyatta satılsa masraf dahil kazanç / risk."""
    k = -float(net_getiri(p["giris"], p["stop"]))
    return float(net_getiri(p["giris"], fiyat)) / k if k > 0 else 0.0


def kotu_gun(a: dict, p: dict) -> float | None:
    """En geç girişten sonraki gün tabanda (%10) açılırsa kayıp: stop o fiyattan çalışır. Yalnız günlük sınırı olan BIST'te."""
    if a["pazar"] != "bist" or not p["lot"]:
        return None
    from kurum.veri_motoru import fiyat_sinirlari
    taban = fiyat_sinirlari(p["giris_ust"])[0]
    return p["lot"] * (p["giris_ust"] + fiyat_adimi(p["giris_ust"])) * (1 + KOMISYON) * -float(net_getiri(p["giris_ust"], min(taban, p["stop"])))


def gereken_hacim(a: dict) -> float | None:
    """Kırılım gününde aranan hacim: son 20 günün ortalamasının 1,2 katı."""
    if not a["hacim"].get("var"):
        return None
    v = a["x"]["Volume"].tail(20)
    return float(v.mean() * HACIM_KAT) if len(v) == 20 and v.mean() > 0 else None


def duzeltmeli_ortalama(a: dict) -> tuple[float, int] | None:
    """Temettüsü düzeltilmiş 200 günlük ortalama (aracı kurumların kullandığı) ve ona göre ana yön. Temettü yoksa None."""
    if not a.get("temettu") or len(a["x"]) < 220:
        return None
    from kurum.veri_motoru import temettulu
    c = temettulu(a["x"], a["temettu"])["Close"].to_numpy(float)
    s200, s50 = c[-200:].mean(), c[-50:].mean()
    egim = s200 / c[-220:-20].mean() - 1
    return float(s200), 1 if c[-1] > s200 and s50 > s200 * .98 and egim > 0 else -1 if c[-1] < s200 and s50 < s200 else 0


def ortalama_notu(a: dict) -> str:
    """İki hesap ayrı yön gösteriyorsa söylenir; aynıysa susar."""
    d = duzeltmeli_ortalama(a)
    ana = a["okuma"]["ana"]
    if d is None or d[1] == ana:
        return ""
    ad = {1: "yukarı", 0: "kararsız", -1: "aşağı"}
    return (f"Ana yön sınırda: temettüyü düşen 200 günlük ortalama {f(round(d[0], 2))}, düşmeyen {f(round(float(a['okuma']['ort']['S200']), 2))}. "
            f"Kurumların kullandığı birinciye göre ana yön {ad[d[1]]}, bizim kuralda {ad[ana]}.")


def _gun(t: date | None, bugun: date) -> int | None:
    return None if t is None or t < bugun else int(np.busday_count(bugun, t))


@pazar.metin
def denetle(a: dict, p: dict, bilanco: date | None = None, temettu: date | None = None, bugun: date | None = None) -> list[tuple[bool, str]]:
    """[(sorun yok mu, cümle)]. Sıra: yön, borsa, güç, kazanç, engel, stop, hacim, adet, kötü gün, takvim."""
    o, out, bugun = a["okuma"], [], bugun or a["tarih"].date()
    ek = lambda ok, m: out.append((bool(ok), m))
    para = pazar.PAZAR[a["pazar"]]["para"]
    ek(o["ana"] > 0, {1: "Ana yön yukarı.", 0: "Ana yön henüz yukarı dönmedi.", -1: "Ana yön aşağı."}[int(o["ana"])] + (" " + ortalama_notu(a) if ortalama_notu(a) else ""))
    g = a.get("genislik")
    if g and a["pazar"] == "bist":
        ek(g["ust200"] >= .5, f"Büyük hisselerin {y(g['ust200'])} kadarı 200 günlük ortalamasının üstünde" + ("." if g["ust200"] >= .5 else ": borsanın geneli zayıf, planların çalışması zorlaşır."))
    if a["goreli"].get("var"):
        k = a["goreli"]["fark"][60]
        ek(k > -.005, f"Üç ayda endeksten {y(abs(k))} {'daha iyi' if k > 0 else 'geride'}." if abs(k) >= .005 else "Üç ayda endeksle aynı.")
    ek(p["ro1"] >= 1, f"İlk satışta 1 lira riske {s(max(p['ro1'], 0))} lira kazanç yeri var" + ("." if p["ro1"] >= 1 else f"; planın oranı ({s(p['ro'])}) ikinci satışa bağlı."))
    b = ilk_engel(a, p)
    if b:
        r = engel_orani(p, b["alt"])
        ek(r >= 1, f"İlk satıştan önce {bolge(b)} direnci var. Fiyat orada takılırsa " + (f"1 lira riske yalnız {oran(r, 1)} lira kalır." if r >= .05 else "kazanç neredeyse hiç kalmaz.") if r < 1 else f"İlk satıştan önce {bolge(b)} direnci var; orada bile 1 lira riske {s(r)} lira kalır.")
    else:
        ek(True, f"Girişle ilk satış ({f(p['h1'])}) arasında kayıtlı direnç yok.")
    u = (p["giris"] - p["stop"]) / o["atr"]
    ic = next((z for z in a["seviyeler"]["destek"] + a["seviyeler"]["direnc"] if z["alt"] < p["stop"] <= z["ust"] < p["giris"]), None)
    ek(u >= STOP_ATR - 1e-6 and not ic, f"Stop girişten {y((p['giris'] - p['stop']) / p['giris'], 1)} aşağıda, {s(u)} günlük olağan oynama kadar" + (": dar, sıradan bir dalgada çalışabilir" if u < STOP_ATR - 1e-6 else "") + (f"; {bolge(ic)} bölgesinin içinde kaldığı için fiyat değip dönebilir." if ic else "."))
    h = gereken_hacim(a)
    if p["kod"] == "yukari" and h:
        ek(True, f"Kırılım günü en az {buyuk(h)} {'lot' if a['pazar'] == 'bist' else 'adet'} işlem görmeli; son gün {buyuk(float(a['x']['Volume'].iloc[-1]))} oldu.")
    ciro = a["islem"]["ciro"]
    if p["lot"] and ciro > 0 and a["hacim"].get("var"):
        pay = p["lot"] * p["giris_ust"] / ciro
        ek(pay <= HACIM_PAYI, f"Bu adet günlük olağan işlemin {'%0,1 kadarından az' if pay < .001 else y(pay, 1) + ' kadarı'}" + (": rahat alınıp satılır." if pay <= HACIM_PAYI else ": emir fiyatı oynatabilir, parçaya böl ya da azalt."))
    kg = kotu_gun(a, p)
    if kg:
        ek(kg <= KOTU_PAY * a["sermaye"], f"Kötü gün: alımın ertesi günü tabandan açılırsa kayıp yaklaşık {f(round(kg))} {para}, paranın {y(kg / a['sermaye'], 1)} kadarı (olağan stopta {f(round(p['en_cok_kayip']))} {para}).")
    for t, ad in ((bilanco, "Bilanço"), (temettu, "Temettü")):
        n = _gun(t, bugun)
        if n is not None and n <= SURE:
            ek(False, f"{ad} tahminen {t:%d.%m.%Y}, {n} iş günü sonra: " + ("fiyat stopu atlayarak açılabilir." if ad == "Bilanço" else "o gün fiyat temettü kadar aşağı açılır; stop ve satış yerleri de o kadar kayar."))
        elif n is not None and ad == "Bilanço":
            ek(True, f"Bilanço tahminen {t:%d.%m.%Y}; planın {SURE} gününe denk gelmiyor.")
    return out


def dikkat_sayisi(l: list[tuple[bool, str]]) -> int:
    return sum(not k for k, _ in l)
