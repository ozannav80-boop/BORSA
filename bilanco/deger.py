"""Değerleme: 'benzer şirketler gibi fiyatlansaydı' ve nakit akışı tablosu. Hedef fiyat değildir; varsayım değişince sonuç değişir."""
from __future__ import annotations

import numpy as np

from bilanco import olcu
from bilanco.tablo import BANKA, SANAYI

ISKONTO, BUYUME = (.08, .10, .12), (.0, .02, .04)                                # enflasyondan arındırılmış varsayımlar; ölçülmüş değildir, ekranda varsayım diye yazılır


def emsal_fiyatlari(a: dict) -> dict:
    """{liste: [{ad, fiyat, nasil}], orta, dagnik}. Kâr sıfıra yakınken çarpan bozulur: fiyatın beşte birinden az ya da beş katından çok çıkan sonuç yazılmaz."""
    o, c, m, f, pay = a["o"], a["c"], a["x"]["medyan"], a["fiyat"], a["sermaye"]
    out = []

    def ekle(ad, v, nasil):
        if v is not None and np.isfinite(v) and .2 * f <= v <= 5 * f:
            out.append(dict(ad=ad, fiyat=float(v), nasil=nasil))
    if not pay:
        return dict(liste=[], orta=None, dagnik=False)
    s = lambda v, n=1: f"{v:.{n}f}".replace(".", ",")
    if c.get("fk") and m.get("fk"):
        ekle("F/K", m["fk"] * o["net"] / pay, f"benzerlerinin ortası {s(m['fk'])}; kendisi {s(c['fk'])}")
    if o["tur"] == SANAYI and c.get("fd_favok") and m.get("fd_favok") and a["kol"] not in ("Holding", "Gayrimenkul"):
        ekle("FD/FAVÖK", (m["fd_favok"] * o["favok"] - (c["fd"] - c["piyasa"])) / pay, f"benzerlerinin ortası {s(m['fd_favok'])}; kendisi {s(c['fd_favok'])}")
    if c.get("pddd") and m.get("pddd"):
        if o["tur"] == BANKA:
            n = [(z["roe"], z["pddd"]) for z in a["x"]["akran"].values() if z.get("roe") and z.get("pddd")]
            if len(n) >= 6 and o.get("roe"):
                x, y = map(np.array, zip(*n))
                e, k = np.polyfit(x, y, 1)
                if e > 0 and x.min() * .8 <= o["roe"] <= x.max() * 1.2:
                    ekle("Kârlılığına göre PD/DD", (k + e * o["roe"]) * o["ozkaynak"] / pay, f"{len(n)} bankada kârlılık arttıkça ödenen PD/DD çizgisi")
        ekle("PD/DD", m["pddd"] * o["ozkaynak"] / pay, f"benzerlerinin ortası {s(m['pddd'], 2)}; kendisi {s(c['pddd'], 2)}")
    v = [q["fiyat"] for q in out]
    return dict(liste=out, orta=float(np.median(v)) if len(v) >= 2 else None, dagnik=len(v) >= 2 and max(v) > 2.5 * min(v))


def nakit_tablosu(a: dict) -> dict | None:
    """İndirgenmiş nakit akışının en yalın hali: olağan serbest nakit marjı × son 12 ay satış, sabit gerçek büyüme. Nakdi düzensiz şirkette None: tablo yanıltır."""
    o, c, t, pay = a["o"], a["c"], a["t"], a["sermaye"]
    if o["tur"] != SANAYI or not pay or not c.get("fd") or not o.get("satis"):
        return None
    sy = olcu.yil_serisi(t, "satis", 5)
    m = [v / sy[y] for y, v in (o.get("serbest_yillar") or {}).items() if sy.get(y)]
    if len(m) < 3 or np.mean(m) <= 0 or sum(q > 0 for q in m) < len(m) - 1 or np.std(m) > np.mean(m):
        return None
    f0, kopru = float(np.mean(m)) * o["satis"], c["fd"] - c["piyasa"]
    return dict(tablo=[[(f0 * (1 + g) / (r - g) - kopru) / pay for g in BUYUME] for r in ISKONTO], iskonto=ISKONTO, buyume=BUYUME, marj=float(np.mean(m)), yil=len(m))
