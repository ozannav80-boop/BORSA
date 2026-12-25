"""Veri tutarlılığı kontrol listesi: ekrana ve grafiğe giden her sayı, ham mumlardan yeniden hesaplanıp karşılaştırılır.

Kalan bir madde varsa ekranda uyarı çıkar. Karar üretmez.
"""
from __future__ import annotations

import numpy as np

from kurum import pazar
from kurum.an_dili import ne_zaman
from kurum.bicim import f, oran
from kurum.veri_motoru import adima_yuvarla


def kontrol(a: dict, canli: dict | None = None) -> list[dict]:
    """[{ad, tamam, detay}]. canli: veri.canli_gun çıktısı (varsa başlıktaki fiyat)."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    x, o, sv, sn, b1, b2 = a["x"], a["okuma"], a["seviyeler"], a["senaryo"], a["birincil"], a["ikincil"]
    c, fy, son = x["Close"], a["fiyat"], x.iloc[-1]
    out: list[dict] = []

    def ekle(ad: str, tamam: bool, detay: str = "") -> None:
        out.append(dict(ad=ad, tamam=bool(tamam), detay=detay))

    ekle("Başlıktaki fiyat ile son mum aynı seriden", abs(float(c.iloc[-1]) - fy) < 1e-6 and (not canli or canli["gun"] != a["tarih"].date() or (a.get("canli") and canli.get("an") != a["canli"]["an"]) or abs(canli["Close"] / fy - 1) < .001),
         f"{f(fy)}, {ne_zaman(a)}")
    ort = {n: float(c.tail(n).mean()) for n in (20, 50, 100, 200)}
    ekle("Ortalamalar mumlardan yeniden hesaplanınca aynı", all(abs(ort[n] - o["ort"][f"S{n}"]) < 1e-6 * fy for n in ort), " · ".join(f"{n} günlük {f(adima_yuvarla(v))}" for n, v in ort.items()))
    ekle("Ortalamalar kendi dönemlerinin en düşük ve en yükseği arasında", all(x["Low"].tail(n).min() <= v <= x["High"].tail(n).max() for n, v in ort.items()))
    ekle("Mumlar geçerli: en yüksek ve en düşük, açılış ve kapanışı kapsıyor", (x["High"].tail(250) >= x[["Open", "Close"]].tail(250).max(axis=1) - 1e-9).all() and (x["Low"].tail(250) <= x[["Open", "Close"]].tail(250).min(axis=1) + 1e-9).all())
    ekle("Bugünkü açık mum tek ve son mum olarak okundu; önceki günlerin hepsi kapanmış" if a.get("canli") else "Yalnız kapanmış günlük mum kullanıldı", a["veri"]["son_gun"] == a["tarih"], "zaman dilimi: günlük" + ("; bugünkü açık mum karara girmedi" if a["veri"]["acik_mum"] else ""))
    dr, ds = sv["direnc"], sv["destek"]
    ekle("Dirençler fiyatın üstünde, destekler altında ve sıralı", all(b["ust"] > fy for b in dr) and all(b["alt"] <= fy + 1e-6 for b in ds) and all(p["ust"] <= q["alt"] for p, q in zip(dr, dr[1:])) and all(p["alt"] >= q["ust"] for p, q in zip(ds, ds[1:])))
    lo, hi = float(x["Low"].tail(260).min()), float(x["High"].tail(260).max())                # ölçek hatası (bölünme, kur) bir yıllık fiyat aralığının dışına taşar
    pl = [p for p in (sn["cekilme"], sn.get("yakin"), sn["kirilim"]) if p]
    fiyat = [v for b in dr + ds if not b["eski"] for v in (b["alt"], b["ust"])] + [p[k] for p in pl for k in ("giris", "stop", "h1", "h2")]
    ekle("Bütün seviyeler aynı ölçekte ve geçerli fiyat adımında", all(.6 * lo < v < 1.6 * hi and abs(adima_yuvarla(v) - v) < 1e-6 for v in fiyat))
    ekle("Sıra doğru: stop < giriş, hedef 1 ≤ hedef 2 < hedef 3", all(p["stop"] < p["giris"] and p["h1"] <= p["h2"] and (p["h3"] is None or p["h2"] < p["h3"]) for p in pl))
    fark = []
    for p in pl:
        m = p["masraf"] * p["giris"]
        fark.append(abs((.5 * (p["h1"] + p["h2"]) - p["giris"] - m) / (p["giris"] - p["stop"] + m) - p["ro"]))
    ekle("Kazanç / risk oranı elle hesapla aynı", all(v < .12 for v in fark), " · ".join(f"{p['ad']} 1:{oran(p['ro'])}" for p in pl))
    ekle("Tek birincil senaryo var ve kararla aynı yönde", b1 is not None and not (o["ana"] < 0 and b1["yon"] > 0) and not (b2 and b2["yon"] == b1["yon"]), f"birincil: {b1['ad'].lower()}" if b1 else "")
    ekle("Birincil senaryonun iptal fiyatı doğru yanda", b1 is None or b1["iptal"] is None or (b1["tetik"] - b1["iptal"]) * b1["yon"] > 0, f"iptal {f(b1['iptal'])}" if b1 and b1["iptal"] else "iptal fiyatı yok")
    pay = [v for q in (sn["once"], b1 and b1["olasilik"]) if q for v in [q["ust"] + q["alt"] + q["hic"]]]
    ekle("Yazılan paylar 100 ediyor ve sınavı geçmiş tablodan", all(abs(v - 1) < .01 for v in pay))
    ekle("Grafikte boş ya da sonsuz değer yok", bool(np.isfinite(son[["Open", "High", "Low", "Close", "S20", "S50", "S100", "S200", "RSI", "ATR"]].astype(float)).all()))
    return out
