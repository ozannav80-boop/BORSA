"""Cümle denetçisi: metindeki iddiaları HAM fiyatla karşılaştırır. Tutmayan cümle ekrana çıkmaz, a["cumle_hatasi"] listesine yazılır.

Anlam listesini (kurum/anlam.py) bilerek KULLANMAZ: aynı hatayı iki yerde birden yapmamak için iddiayı mumlardan, seviyelerden ve planlardan kendisi hesaplar.
Yeni bir iddia yazan herkes buraya kuralını da ekler (CLAUDE.md "Ekleme kuralı").
"""
from __future__ import annotations

import math
import re
from functools import wraps
from typing import Callable

import pandas as pd

N = r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)"
BOL = re.compile(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ0-9“\"'*])")
PAY = 0.006                                                                     # yazılan sayı yuvarlanmıştır


def sayi(m: str) -> float:
    return float(m.replace(".", "").replace(",", "."))


class _Ham:
    """İddiaların karşılaştırıldığı ham veriler."""

    def __init__(self, a: dict):
        x, self.a = a["x"], a
        self.c, self.o, self.v = x["Close"], a["okuma"], x["Volume"]
        self.f, self.at = float(self.c.iloc[-1]), a["okuma"]["atr"]
        self.pay = 6e-5 if a["pazar"] in ("kur", "parite") else PAY if self.f >= 1 else PAY * self.f      # dövizde dört ondalık yazılır
        self.ds, self.dr = a["seviyeler"]["destek"], a["seviyeler"]["direnc"]
        self.uzak_dur = a["karar"]["karar"] == "UZAK DUR"
        self.plan = [] if self.uzak_dur else [p for p in (a["senaryo"]["kirilim"], a["senaryo"]["cekilme"], a["senaryo"].get("yakin")) if p and p["uygun"]]
        self.degisim = float(self.c.iloc[-1] / self.c.iloc[-2] - 1)

    def sma(self, n: int):
        return self.c.rolling(n).mean()

    def sert(self) -> bool:
        return abs(self.c.iloc[-1] - self.c.iloc[-2]) >= 1.2 * self.at

    def macd_egim(self) -> float:
        """MACD farkının son üç günlük değişimi, kapanışlardan ayrıca hesaplanır."""
        m = self.c.ewm(span=12, adjust=False).mean() - self.c.ewm(span=26, adjust=False).mean()
        d = m - m.ewm(span=9, adjust=False).mean()
        return float(d.iloc[-1] - d.iloc[-4])

    def hafta(self):
        """Tamamlanmış haftaların kapanışı; hafta sonu da işlem varsa hafta pazar biter."""
        ix = self.c.index
        yedi = int((ix[-28:].weekday >= 5).sum()) >= 4
        w = self.c.groupby(ix.to_period("W-SUN" if yedi else "W-FRI")).last()
        return w if ix[-1].weekday() == (6 if yedi else 4) else w.iloc[:-1]

    def yedi_sart(self) -> int:
        c, x = self.c, self.a["x"]
        o = {n: c.rolling(n).mean() for n in (50, 150, 200)}
        a5, a15, a20 = (float(o[n].iloc[-1]) for n in (50, 150, 200))
        return sum((self.f > max(a15, a20), a15 > a20, a20 > float(o[200].iloc[-22]), a5 > max(a15, a20), self.f > a5, self.f >= 1.3 * float(x["Low"].iloc[-252:].min()), self.f >= .75 * float(x["High"].iloc[-252:].max())))

    def destek_var(self, alt: float) -> bool:
        """alt fiyatının altında 2,5 günlük olağan hareket içinde kayıtlı destek var mı?"""
        return any(b["ust"] < alt - 1e-9 and alt - b["ust"] <= 2.5 * self.at for b in self.ds)


def _pct(m: re.Match, deger: float, kat: float = 1) -> bool:
    yazilan = m[1]
    return abs(sayi(yazilan) - 100 * abs(deger) * kat) <= (.06 if "," in yazilan else .6)


def _sure(h: _Ham, n: int, yon: int) -> bool:
    fark = (h.c - h.sma(50)).dropna()
    yan = (fark > 0) if yon > 0 else (fark < 0)
    return abs(int(yan[::-1].cumprod().sum()) - n) <= 1


def _yakin_mi(h: _Ham, b: list, yon: int) -> bool:
    return bool(b) and (b[0]["alt"] - h.f if yon > 0 else h.f - b[0]["ust"]) <= min(h.at, .0305 * h.f)


def _dar_aralik(h: _Ham, n: int) -> int:
    """Kapanış, sondan önceki n-1 günün en yükseğinin üstünde mi (+1), en düşüğünün altında mı (-1)? Mumlardan bakılır."""
    x = h.a["x"].iloc[-n:-1]
    return 0 if not len(x) else 1 if h.f > x["High"].max() + 1e-9 else -1 if h.f < x["Low"].min() - 1e-9 else 0


def _guc_yonu(h: _Ham, m: re.Match) -> bool:
    """Gücün hızı: MACD farkının üç günlük değişimi ile son gün ters düşüyorsa düz "artıyor / azalıyor" denmez."""
    c = h.c
    q = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    d = q - q.ewm(span=9, adjust=False).mean()
    uc, bir = float(d.iloc[-1] - d.iloc[-4]) * (1 if m[1] == "alıcıda" else -1), float(d.iloc[-1] - d.iloc[-2]) * (1 if m[1] == "alıcıda" else -1)
    gun = float(c.iloc[-1] - c.iloc[-2]) * (1 if m[1] == "alıcıda" else -1)
    ters = uc * bir < 0 and abs(bir) >= .5 * abs(uc) or (gun <= -.5 * h.at if uc > 0 else gun >= .5 * h.at)
    return (uc > 0) == m[2].startswith("artıyor") and ters == ("son gün" in m[2])


def _olay(h: _Ham, seviye: float, otede: bool) -> bool:
    e = h.a["yapi"]["gunluk"]["son"]
    return bool(e) and abs(e["seviye"] - seviye) <= h.pay * max(1, seviye) and ((h.f - e["seviye"]) * e["yon"] > 0) == otede


def _esit(yazilan: float, gercek: float) -> bool:
    """Fiyat adımına yuvarlanmış sayı; kuruşluk hissede bir adım binde üçü aşar."""
    return abs(yazilan - gercek) <= max(.003 * gercek, .0051 if gercek >= .1 else 0)


def _kirildi(h: _Ham, tarih: str, seviye: float) -> int | None:
    """Kırılımın kaç gün önce olduğu: o gün üstünde, bir gün önce altında (ya da tam üstünde değil) kapanmış olmalı. Tutmuyorsa None."""
    c, ix = h.c, h.c.index
    i = next((q for q in range(len(c) - 1, max(len(c) - 15, 0), -1) if f"{ix[q]:%d.%m}" == tarih), None)
    return len(c) - 1 - i if i is not None and c.iloc[i] > seviye - h.pay and c.iloc[i - 1] <= seviye + h.pay else None


def _kapanislar(h: _Ham, n: int) -> list[float]:
    """Kırılımdan sonra kapanmış günler; gün bitmediyse bugünkü fiyat kapanış sayılmaz."""
    c = [float(v) for v in h.c.iloc[len(h.c) - n:]] if n else []
    return c[:-1] if h.a.get("canli") else c


def _kirilim_hali(ne: str) -> Callable[[_Ham, re.Match], bool]:
    def bak(h: _Ham, m: re.Match) -> bool:
        p, t = (m["p"], m["t"])
        p = sayi(p)
        n = _kirildi(h, t, p)
        if n is None:
            return False
        c = _kapanislar(h, n)
        alt, g = [v < p - h.pay for v in c], m.groupdict().get("g")
        alt_ = [v < p + h.pay for v in c]                                        # yazılan seviye yuvarlanmış olabilir
        return {"yalanci": any(alt_[:5]) and h.f < p + h.pay, "bozuldu": h.f < p + h.pay and any(alt_[5:]) and not any(alt[:5]), "yeniden": any(alt_) and h.f > p - h.pay,
                "sag": not any(alt) and h.f > p - h.pay and len(c) == int(g or 0), "gun_alti": bool(h.a.get("canli")) and h.f < p + h.pay and not (alt and alt[-1])}[ne]
    return bak


def _kirilim_hacmi(h: _Ham, m: re.Match) -> bool:
    """Yazılan kat, son iki haftadaki bir yukarı geçiş gününün hacmi mi; söz de o kata uyuyor mu?"""
    v, k = h.v.astype(float), sayi(m[1])
    kat = (v / v.shift(1).rolling(20, min_periods=5).mean()).iloc[-12:]
    soz = k >= 1.15 if "destekliyor" in m[2] else k <= .95 if "zayıf" in m[2] else .85 <= k <= 1.25
    return soz and any(abs(q - k) <= .06 for q in kat)


def _adet(h: _Ham, lot: float, kayip: float, ust: float | None = None) -> bool:
    """Yazılan adet: stopta kaybı plan fiyatından yeniden hesaplanır; %1 kuralını ve açık işlemlerle birlikte %4 sınırını aşamaz."""
    S, z = h.a["sermaye"], h.a.get("pozisyon")
    acik = sum(max(0.0, (q["giris"] - q["stop"]) * q["yon"]) * q["lot"] for q in z["acik"] if q["giris"] and q["stop"] and q["lot"]) if z else 0.0
    for p in h.plan:
        g = p["giris_ust"]
        k = lot * (g - p["stop"] + p["masraf"] * g)                               # masraf payı yaklaşık; bu yüzden küçük bir pay bırakılır
        if (ust is None or _esit(ust, g)) and abs(k - kayip) <= .6 + .02 * k and kayip <= .01 * S + .6 and (not z or kayip + acik <= .04 * S + .6) and not (z and z["fren"] == "dur"):
            return True
    return False


def _plan_stop(h: _Ham, v: float) -> bool:
    pl = [p for p in (h.a["senaryo"]["kirilim"], h.a["senaryo"]["cekilme"], h.a["senaryo"].get("yakin")) if p]
    g = h.a.get("guclu") or {}                                                   # güçlü destek planının kendi stopu; doğruluğunu _trade_karti ayrıca sınar
    return any(abs(p["stop"] - v) < h.pay for p in pl) or (g.get("hal") is not None and abs(g["stop"] - v) < h.pay)


def _ilk_uyari(h: _Ham, v: float) -> bool:
    asg = h.a["senaryo"]["asagi"]
    return v < h.f + 1e-6 and not any(p["kod"] != "yukari" and v < p["stop"] - h.pay for p in h.plan) and not (asg and v < asg["kayip"] - h.pay)


def _gorus(h: _Ham, v: float, fiil: str) -> bool:
    """'Değişir' ancak ana yön kuralı o fiyatta gerçekten dönüyorsa: düşüşte 200 günlük ortalama aşılmalı."""
    if h.o["ana"] >= 0 or v < h.f:
        return True
    s200 = float(h.sma(200).iloc[-1])
    return (v >= s200 * (1 - 1e-6)) == (fiil == "değişir")


def _gorus_alt(h: _Ham, m: re.Match) -> bool:
    """Yükselen hissede görüş fiyatı: fiyatın altında, bir desteğin alt kenarında ya da eski bir dipte; 'değişir' ancak orası 200 günlük ortalamanın altındaysa denir."""
    v, s200, low = sayi(m[1]), float(h.sma(200).iloc[-1]), h.a["x"]["Low"]
    yer = any(abs(v - b["alt"]) <= .5 * h.at for b in h.ds) or float((low - v).abs().min()) <= max(h.pay, .003 * v)
    return v < h.f and yer and (not math.isfinite(s200) or (v <= s200 * (1 + 1e-6) and h.f >= s200) == (m[2] == "değişir"))


def _kutu_plan(h: _Ham, m: re.Match) -> bool:
    """Kutudaki alım satırı: motorun bir planıyla aynı altı fiyat, doğru yanda, doğru sırada ve oranı hesapla yeterli."""
    en, st, h1, h2 = (sayi(m[k]) for k in ("en", "stop", "h1", "h2"))
    t = sayi(m["t"]) if m["t"] else None
    for p in h.plan:
        if all(_esit(a_, b_) for a_, b_ in ((en, p["giris_ust"]), (st, p["stop"]), (h1, p["h1"]), (h2, p["h2"]))) and (t is None or _esit(t, p["tetik"])):
            g = p["giris"]
            return st < g <= en < h1 <= h2 and ((h1 + h2) / 2 - g) / (g - st) >= 1.5 and (t is None or (t >= h.f - h.pay if p["kod"] == "yukari" else t <= h.f + h.pay))
    return False


def _yolda(h: _Ham, m: re.Match) -> bool:
    """Yazılan bölge, o planın girişi ile ilk satışı arasındaki İLK direnç olmalı."""
    p = next((p for p in h.plan if _esit(sayi(m["en"]), p["giris_ust"]) and _esit(sayi(m["h1"]), p["h1"])), None)
    b = p and next((b for b in h.dr if p["giris"] < b["alt"] < p["h1"] - 1e-9), None)
    return bool(b) and _esit(sayi(m[3]), b["alt"])


def _kutu_bolge(h: _Ham, m: re.Match) -> bool:
    """Kutudaki destekler fiyatın altında, dirençler üstünde; yakından uzağa ve hiçbiri atlanmadan."""
    alt, l = m[1] == "Destek", h.ds if m[1] == "Destek" else h.dr
    v = [(sayi(q[1]), sayi(q[2] or q[1])) for q in re.finditer(N + "(?:–" + N + r")? \(", m[2])]
    return len(v) == min(3, len(l)) and all(_esit(x, b["alt"]) and _esit(z, b["ust"]) for (x, z), b in zip(v, l)) and v == sorted(v, reverse=alt) \
        and all(z <= h.f + h.pay if alt else x >= h.f - h.pay for x, z in v)


def _kutu_satim(h: _Ham, m: re.Match) -> bool:
    """Uyarı fiyatı gerçek bir yer olmalı: bir desteğin alt kenarı, bir planın stopu ya da son 10-20 günün dibi. Sıradaki yer, altındaki ilk desteğin üst kenarıdır."""
    v, low = sayi(m[1]), h.a["x"]["Low"]
    yer = [b["alt"] for b in h.ds] + [p["stop"] for p in (h.a["senaryo"].get(k) for k in ("kirilim", "cekilme", "yakin")) if p] + [float(low.tail(n).min()) for n in (10, 20)]
    alt = [b["ust"] for b in h.ds if b["ust"] < v - 1e-9]
    return v <= h.f + h.pay and any(_esit(v, q) for q in yer) and (m[2] is None or bool(alt) and _esit(sayi(m[2]), max(alt)))


def _uzak_destek(h: _Ham, m: re.Match) -> bool:
    """Uyarı fiyatının altında 4 günlük oynama boyunca destek yok; yazılan yer altındaki ilk desteğin üst kenarı ve uzaklığı doğru."""
    v, u = sayi(m[1]), sayi(m[2])
    alt = [b["ust"] for b in h.ds if b["ust"] < v - 1e-9]
    return bool(alt) and _esit(u, max(alt)) and v - u > 3.9 * h.at and abs(100 * (1 - u / h.f) - sayi(m[3])) <= .6


def _aralik(h: _Ham, m: re.Match) -> bool:
    """20 günlük olağan aralık, kapanışlardan ayrıca hesaplanır: son 60 getirinin yarı ömrü 20 gün olan karekök ortalaması x kök 20."""
    r = [math.log(float(b) / float(a_)) for a_, b in zip(h.c.iloc[-61:-1], h.c.iloc[-60:])]
    w = [.5 ** ((59 - i) / 20) for i in range(60)]
    s = math.sqrt(sum(q * z * z for q, z in zip(w, r)) / sum(w) * 20)
    return _esit(sayi(m[1]), h.f * math.exp(-s)) and _esit(sayi(m[2]), h.f * math.exp(s))


def _aralik_ustu(h: _Ham, m: re.Match) -> bool:
    """Yazılan satış yerleri gerçekten planların satış yeri ve aralığın üst ucunun üstünde."""
    ust = float(h.a["bant"][20][1])
    return all(any(_esit(sayi(v), p[k]) for p in h.plan for k in ("h1", "h2")) and sayi(v) > ust - .003 * ust for v in re.findall(N, m[1]))


def _uzak_kalkar(h: _Ham, m: re.Match) -> bool:
    """Yarın tam bu fiyatta kapansa ana yön hâlâ aşağı mı, bir adım üstünde kapansa kalkıyor mu? Kapanışlardan ayrıca hesaplanır."""
    c = h.c.iloc[:-1] if h.a.get("canli") else h.c                                # gün içinde "sıradaki kapanış" bugününkidir
    v, uzun, orta = sayi(m[1]), c.iloc[-199:].sum(), c.iloc[-49:].sum()

    def asagi(k: float) -> bool:
        s200 = (uzun + k) / 200
        return k <= s200 + 1e-9 and (orta + k) / 50 <= s200 + 1e-9
    return h.uzak_dur and v > h.f and asagi(v) and not asagi(v * 1.004 + (.011 if v >= 1 or h.a["pazar"] == "bist" else .0005 * v))


def _islemsiz(h: _Ham, alt: float, ust: float) -> bool:
    """Son 5 günden önceki bir yılda o aralıkta hiçbir mum yok mu?"""
    x = h.a["x"].iloc[-251:-5]
    return not bool(((x["Low"] <= ust) & (x["High"] >= alt)).any())


def _gorus_yeri(h: _Ham, v: float) -> bool:
    """Görüş fiyatı bir direncin üst kenarı ya da bir üst fiyat adımına yuvarlanmış 200 günlük ortalamadır (MARTI: ortalama 1,9628, yazılan 1,97)."""
    s200 = float(h.sma(200).iloc[-1])
    return any(_esit(v, b["ust"]) for b in h.dr) or _esit(v, s200) or 0 <= v - s200 <= .0101


def _yeni_uc(h: _Ham, m: re.Match) -> bool:
    """Son 5 günden önceki bir yılda o uca hiç gelinmemiş olmalı; mumlardan ayrıca bakılır."""
    x = h.a["x"].iloc[-251:]
    return bool(x["Low"].iloc[-5:].min() < x["Low"].iloc[:-5].min() if "di" in m[1].split()[-1] else x["High"].iloc[-5:].max() > x["High"].iloc[:-5].max())


def _hamle(h: _Ham) -> tuple[float, float]:
    """(ADX, yukarı eksi aşağı hamle payı): 14 günlük, en yüksek ve en düşükten ayrıca hesaplanır."""
    x, o = h.a["x"], lambda s: s.ewm(alpha=1 / 14, adjust=False).mean()
    u, d = x["High"].diff(), -x["Low"].diff()
    p, n = o(u.where((u > d) & (u > 0), 0.0)), o(d.where((d > u) & (d > 0), 0.0))
    pay = (p - n) / (p + n).where(p + n > 0)
    return float(o(100 * pay.abs()).iloc[-1]), float(pay.iloc[-1])


def _buyuk_resim(h: _Ham) -> int:
    """Kapanmış ay ve haftaların ortalamalarından yön (6/12 ay, 10/30 hafta); kapanışlardan ayrıca hesaplanır."""
    ix, w = h.c.index, h.hafta()
    son = ix[-1] + (pd.offsets.MonthEnd(0) if (ix[-28:].weekday >= 5).sum() >= 4 else pd.offsets.BMonthEnd(0))
    ay = h.c.groupby(ix.to_period("M")).last()
    y = []
    for s, hz, yv in ((ay.iloc[:-1] if ix[-1] < son else ay, 6, 12), (w, 10, 30)):
        if len(s) >= yv + 3:
            q, u = (float(s.ewm(span=n, adjust=False).mean().iloc[-1]) for n in (hz, yv))
            y.append(1 if s.iloc[-1] > u and q > u else -1 if s.iloc[-1] < u and q < u else 0)
    return 0 if not y or min(y) * max(y) < 0 else 1 if max(y) > 0 else -1 if min(y) < 0 else 0


# (ad, kalıp, doğru mu?). Kalıp cümlede geçmiyorsa kural susar.
def _pct_isaretli(gercek: float, isaret: str, yazilan: float) -> bool:
    return abs(100 * gercek - (yazilan if isaret == "+" else -yazilan)) <= .12


def _bugun(h: _Ham, ad: str) -> float:
    return float(h.a["x"][ad].iloc[-1])


def _gunu(h: _Ham, m: str) -> int | None:
    """"29.12 günü" ya da "bugün" sözünün mum sırası (son 5 gün içinde)."""
    ix = h.c.index
    return len(ix) - 1 if m == "bugün" else next((q for q in range(len(ix) - 1, max(len(ix) - 6, 0), -1) if f"{ix[q]:%d.%m} günü" == m), None)


def _gun_hacmi(h: _Ham, i: int) -> float:
    return float(h.v.iloc[i] / h.v.iloc[i - 20:i].mean())


def _sebep_say(h: _Ham, m: re.Match) -> bool:
    n = len(m[3].split(", "))
    return n == int(m[1]) and (not m[2] or n >= 4)


def _sebep_destek(h: _Ham, m: re.Match) -> bool:
    i, x = _gunu(h, m[1]), h.a["x"]
    v = sayi(m[2])
    pay = max(h.pay, .003 * v)
    return i is not None and x["Low"].iloc[i] <= v + pay and x["Close"].iloc[i] > max(v - pay, x["Open"].iloc[i]) and h.f > v - pay


def _sebep_kirilim(h: _Ham, m: re.Match) -> bool:
    i, v = _gunu(h, m[1]), sayi(m[2])
    pay = max(h.pay, .003 * v)
    return i is not None and h.c.iloc[i - 1] <= v + pay and h.c.iloc[i] > v - pay and h.f > v - pay and abs(_gun_hacmi(h, i) - sayi(m[3])) <= .06


def _sebep_alici(h: _Ham, m: re.Match) -> bool:
    i = _gunu(h, m[1])
    return i is not None and abs(100 * (h.c.iloc[i] / h.c.iloc[i - 1] - 1) - sayi(m[2])) <= .06 and abs(_gun_hacmi(h, i) - sayi(m[3])) <= .06


def _sebep_rsi(h: _Ham, m: re.Match) -> bool:
    d = h.c.diff()
    g, k = (v.ewm(alpha=1 / 14, adjust=False).mean() for v in (d.clip(lower=0), -d.clip(upper=0)))
    r = 100 - 100 / (1 + g / k)
    return abs(float(r.tail(10).min()) - sayi(m[1])) <= 1.1 and abs(float(r.iloc[-1]) - sayi(m[2])) <= 1.1


def _sebep_dip(h: _Ham, m: re.Match) -> bool:
    u, v, l = sayi(m[1]), sayi(m[2]), h.a["x"]["Low"]
    return u < v < h.f + h.pay and all(((l - q).abs() <= max(h.pay, .003 * q)).any() for q in (u, v))


def _endeks_gunu(h: _Ham, m: re.Match) -> bool:
    e, i = h.a["endeks"]["Close"], _gunu(h, m[1])
    t = h.c.index[i] if i is not None else None
    o = e[e.index <= t] if t is not None else e.iloc[:0]
    return len(o) > 1 and abs(100 * (o.iloc[-1] / o.iloc[-2] - 1) - sayi(m[2])) <= .06 and e.iloc[-1] > o.iloc[-2]


def _endeks_farki(h: _Ham, m: re.Match) -> bool:
    e = h.a["endeks"]["Close"]
    v = [float(e[e.index <= t].iloc[-1]) for t in (h.c.index[-1], h.c.index[-21])]
    return abs(100 * (h.c.iloc[-1] / h.c.iloc[-21] - v[0] / v[1]) - sayi(m[1])) <= .6


def _yeni_yer(h: _Ham, m: re.Match) -> bool:
    """Son günün mumu yere değip yükselişle üstünde bitti ve dünkü geri çekilme yeri (a["dun_yer"]) başka bir fiyattı."""
    x = h.a["x"]
    b, dun = x.iloc[-1], h.a.get("dun_yer")
    yer = [p for p in (h.a["senaryo"].get("cekilme"), h.a["senaryo"].get("yakin")) if p]      # oranı dar olduğu için plan sayılmayan yer de ayrıntıda anlatılır
    return any(b["Low"] <= p["tetik"] + 1e-9 < b["Close"] and b["Close"] > b["Open"] and (p["kuruldu"] == x.index[-1] if p["kod"] == "yakin" else dun is None or abs(dun - p["tetik"]) > .24 * h.at) for p in yer)


def _trade_karti(h: _Ham, m: re.Match) -> bool:
    """Karttaki tek plan: fiyatlar aynı planın; ilk satışın kazancı en az stoptaki kayıp kadar, satış yerleri şimdiki fiyatın üstünde."""
    en, st, h1, h2 = (sayi(m[k]) for k in ("en", "s", "h1", "h2"))
    return h1 > h.f and any(_esit(st, q[1]) and _esit(h1, q[2]) and _esit(h2, q[3]) and q[1] < q[0] <= en + h.pay and en < q[3] and (q[2] - q[0]) >= .97 * (q[0] - q[1]) for q in _planlari(h))


def _planlari(h: _Ham) -> list[tuple[float, float, float, float]]:
    """(giriş, stop, 1. satış, 2. satış): motorun planları ve güçlü destek planı."""
    g = h.a.get("guclu") or {}
    return [(p["giris"], p["stop"], p["h1"], p["h2"]) for p in h.plan] + ([(g["giris"], g["stop"], g["h1"], g["h2"])] if g.get("hal") else [])


def _trade_satiri(h: _Ham, m: re.Match) -> bool:
    """Stop ve satışlar aynı planın, yüzdeler o planın girişine göre; en çok alış stop ile ilk satışın arasında."""
    en, st, h1, h2 = (sayi(m[k]) for k in ("en", "s", "h1", "h2"))
    return any(_esit(st, q[1]) and _esit(h1, q[2]) and _esit(h2, q[3]) and q[1] < q[0] <= en + h.pay and en < q[3] and all(abs(100 * (v / q[0] - 1) - i * sayi(m[k])) <= .12 for v, i, k in ((q[1], -1, "ys"), (q[2], 1, "y1"), (q[3], 1, "y2"))) for q in _planlari(h))


def _simdi_alinirsa(h: _Ham, m: re.Match) -> bool:
    """Bugünkü fiyattan kazanç / risk, masraf payıyla ham fiyattan ayrıca hesaplanır."""
    g = h.f + max(.004 * h.f, .003 * h.f + .02 if 1 <= h.f < 20 and h.a["pazar"] in ("bist", "abd") else 0)          # birkaç liralık hissede bir kuruşluk fiyat adımı masrafın çoğudur (CANTE 1,68)
    r = [(.5 * (q[2] + q[3]) - g) / (g - q[1]) for q in _planlari(h) if g > q[1]]
    v = sayi(m[2])
    return _esit(sayi(m[1]), h.f) and any(abs(max(z, 0) - v) <= .15 + .08 * v for z in r)


def _stop_icinde(h: _Ham, m: re.Match) -> bool:
    b = next((b for b in h.ds if _esit(sayi(m[1]), b["alt"]) and _esit(sayi(m[2] or m[1]), b["ust"])), None)
    return bool(b) and any(b["alt"] < q[1] <= b["ust"] + h.pay for q in _planlari(h)) and b["alt"] - .8 * h.at < sayi(m[3]) < b["alt"]


def _kisaca_elinde(h: _Ham, m: re.Match) -> bool:
    """Uyarı fiyatı gerçek bir yer olmalı ve bugünkü fiyatın üstünde olamaz (sıradaki yer yazılmaz)."""
    q = re.match(N + "(yok)?", m[1])
    return bool(q) and _kutu_satim(h, q)


GUNU = r"(\d\d\.\d\d günü|bugün) "

KURAL: list[tuple[str, re.Pattern, Callable[[_Ham, re.Match], bool]]] = [(ad, re.compile(k), g) for ad, k, g in (
    ("altta yakın destek yok", r"^Altta yakın (?:bir )?destek yok", lambda h, m: not h.destek_var(h.f + 1e-6)),
    ("fiyatın altında destek yok", N + r" altında (?:kapanış|kapanışta)[^;.]*; alt(?:ında|ta) yakın destek yok", lambda h, m: not h.destek_var(sayi(m[1]))),
    ("en yakın destek", r"En yakın destek " + N, lambda h, m: bool(h.ds) and abs(h.ds[0]["alt"] - sayi(m[1])) < h.pay and h.f - h.ds[0]["ust"] <= 2.5 * h.at + 1e-6),
    ("üstte direnç yok", N + r" üstünde kayıtlı bir direnç yok", lambda h, m: not any(b["alt"] > sayi(m[1]) + h.pay for b in h.dr)),
    ("hiç direnç yok", r"Üstte kayıtlı bir direnç yok", lambda h, m: not h.dr),
    ("geri döndü", N + r" (?:üstüne çıkış|altına sarkma) tutmadı, fiyat geri döndü", lambda h, m: _olay(h, sayi(m[1]), False)),
    ("yeniden geçti", N + r" (?:üstüne ilk çıkış|altına ilk sarkma) tutmamıştı, fiyat yeniden", lambda h, m: _olay(h, sayi(m[1]), True)),
    ("yukarı kırdı", N + r" seviyesini yukarı kırdı", lambda h, m: h.f > sayi(m[1]) + 1e-6),
    ("aşağı kırdı", N + r" seviyesini aşağı kırdı", lambda h, m: h.f < sayi(m[1]) - 1e-6),
    ("sıkışıyor", r"(\d+) gündür dar bir alanda sıkışıyor", lambda h, m: not h.sert() and _dar_aralik(h, int(m[1])) == 0),
    ("dar alandan çıktı", r"(\d+) günlük dar alanının (üstünde|altında) kapattı", lambda h, m: _dar_aralik(h, int(m[1])) == (1 if m[2] == "üstünde" else -1)),
    ("gücün hızı", r"Güç (alıcıda|satıcıda) ve (artıyordu ama son gün zayıfladı|azalıyordu ama son gün yeniden arttı|artıyor|azalıyor)", _guc_yonu),
    ("fiyat zaten orada", r"(?:Fiyat zaten |fiyat zaten |beklediğim yerde \(|\*\*Alım \([^)]*\):\*\* (?=[\d.,]+ seviyesine \(fiyat zaten))" + N, lambda h, m: abs(h.f - sayi(m[1])) <= .26 * h.at + h.pay),
    ("sert gün", r"dar alanın ardından sert (yükseldi|düştü)", lambda h, m: h.sert() and (h.degisim > 0) == (m[1] == "yükseldi")),
    ("satışın hızı kesilmiş", r"satışın hızı kesilmiş", lambda h, m: h.macd_egim() > 0 and h.c.iloc[-2] - h.c.iloc[-1] < .5 * h.at),
    ("dinleniyor", r"(?:geride|şu an) dinleniyor", lambda h, m: h.c.iloc[-6] - h.c.iloc[-1] <= 2.5 * h.at),
    ("sert geri çekildi", r"son günlerde sert geri çekildi", lambda h, m: h.c.iloc[-6] - h.c.iloc[-1] > 2.5 * h.at),
    ("ilk direnç payı", r"[İi]lk dirence %" + N + r" yer", lambda h, m: bool(h.dr) and _pct(m, h.dr[0]["alt"] / h.f - 1)),
    ("asıl direnç payı", r"[Aa]sıl dirence \(" + N + r"\) %" + N + r" yer", lambda h, m: any(b["sinif"] >= 1 and abs(b["alt"] - sayi(m[1])) < h.pay for b in h.dr) and h.dr[0]["alt"] < sayi(m[1])),
    ("sıradaki destek atlanmaz", N + r" altında (?:kapan|günlük kapan)[^.]*[Ss]onraki destek " + N, lambda h, m: not any(sayi(m[2]) + h.pay < b["ust"] < sayi(m[1]) - h.pay for b in h.ds)),
    ("arada direnç", N + r"(?:\*\* \(%[^)]*\):?)? üstünde (?:hacimli |günlük )?kapanış (?:gelirse bakılacak yer|→) " + N + r"(, arada)?", lambda h, m: bool(m[3]) or not any(sayi(m[1]) + h.pay < b["alt"] and b["ust"] < sayi(m[2]) - h.pay for b in h.dr) or not h.a["senaryo"]["kirilim"] or abs(h.a["senaryo"]["kirilim"]["tetik"] - sayi(m[1])) > h.pay),
    ("aradaki dirençlerin hepsi", N + r"(?:\*\* \(%[^)]*\))?:? üstünde [^.;]*?(?: yer|→) " + N + r", arada (.+?)(?: dirençleri| direnci) var", lambda h, m: len(re.split(r", | ve ", m[3])) == sum(b["alt"] >= sayi(m[1]) - h.pay and sayi(m[1]) + h.pay < b["ust"] < sayi(m[2]) - 1e-9 for b in h.dr)),
    ("önce ara direnç", r"Önünde önce " + N, lambda h, m: bool(h.dr) and h.dr[0]["sinif"] == 0 and abs(h.dr[0]["alt"] - sayi(m[1])) < h.pay),
    ("satış sertleşti", r"satış yeniden sertleşti", lambda h, m: h.sert() and h.degisim < 0),
    ("son gün yükseldi", r"Son gün %" + N + r" (?:yükseldi|yükselip)", lambda h, m: h.degisim > 0 and _pct(m, h.degisim)),
    ("son gün düştü", r"Son gün %" + N + r" (?:düştü|düşüp)", lambda h, m: h.degisim < 0 and _pct(m, h.degisim)),
    ("gün artıda", r"%" + N + r" artıda", lambda h, m: h.degisim > 0 and _pct(m, h.degisim)),
    ("gün ekside", r"%" + N + r" ekside", lambda h, m: h.degisim < 0 and _pct(m, h.degisim)),
    ("hacim katı", r"(?:hacim|hacmi) olağanın " + N + r" kat", lambda h, m: abs(h.v.iloc[-1] / h.v.iloc[-21:-1].mean() - sayi(m[1])) <= .06),
    ("gündür üstünde", r"(\d+) gündür 50 günlük ortalamasının üstünde", lambda h, m: _sure(h, int(m[1]), 1)),
    ("gündür altında", r"(\d+) gündür 50 günlük ortalamasının altında", lambda h, m: _sure(h, int(m[1]), -1)),
    ("200 günlüğün altında", r"200 günlük ortalamasının %" + N + r" altında", lambda h, m: _pct(m, h.f / float(h.sma(200).iloc[-1]) - 1) and h.f < float(h.sma(200).iloc[-1])),
    ("tepki var", r"\*\*Tepki yükselişi var\*\* \(\d+ gündür\)", lambda h, m: max(float(h.sma(20).iloc[-1]), float(h.sma(50).iloc[-1])) < h.f < float(h.sma(200).iloc[-1]) and float(h.sma(50).iloc[-1]) < float(h.sma(200).iloc[-1])),
    ("tepki yok", r"Tepki yükselişi yok\.\*\*", lambda h, m: float(h.sma(200).iloc[-1]) > h.f),
    ("tepki işareti", r"İlk işareti " + N + r" üstünde günlük kapanış", lambda h, m: sayi(m[1]) >= max(h.f, float(h.sma(20).iloc[-1]), float(h.sma(50).iloc[-1])) - h.pay - .004 * h.f),
    ("tepki biter", N + r" altında kapanırsa tepki biter", lambda h, m: max(float(h.sma(20).iloc[-1]), float(h.sma(50).iloc[-1])) - h.pay - .004 * h.f <= sayi(m[1]) <= h.f + h.pay + .004 * h.f),
    ("ilk direnç", r"Kârdaysan:\*\* ilk direnç " + N + "(?:–" + N + r")? \(%[+]?" + N + r"\)", lambda h, m: bool(h.dr) and _esit(sayi(m[1]), h.dr[0]["alt"]) and _esit(sayi(m[2] or m[1]), h.dr[0]["ust"]) and abs(100 * max(0.0, h.dr[0]["alt"] / h.f - 1) - sayi(m[3])) <= .06),
    ("üstte direnç yok", r"[Üü]stte kayıtlı direnç yok", lambda h, m: not h.dr),
    ("trade aralığı", r"alış(?: tarafı)? \*\*" + N + "(?:–" + N + r")?\*\*, satış(?: tarafı)? \*\*" + N + "(?:–" + N + r")?\*\*", lambda h, m: bool(h.ds and h.dr) and all(_esit(sayi(v), g) for v, g in ((m[1], h.ds[0]["alt"]), (m[2] or m[1], h.ds[0]["ust"]), (m[3], h.dr[0]["alt"]), (m[4] or m[3], h.dr[0]["ust"])))),
    ("aralık dar", r"aralığı riske değmez", lambda h, m: bool(h.ds and h.dr) and (h.dr[0]["ust"] / h.ds[0]["alt"] - 1 < .02 + .003 + .025 or h.dr[0]["alt"] - h.ds[0]["ust"] < h.ds[0]["ust"] - h.ds[0]["alt"] or h.dr[0]["alt"] / h.ds[0]["ust"] - 1 < .003 + 2.1 * (.01 if h.f < 20 else .0025 * h.f) / h.f)),
    ("aralık riske değer", r"Kısa trade aralığı:\*\*", lambda h, m: bool(h.ds and h.dr) and h.dr[0]["alt"] - h.ds[0]["ust"] >= h.ds[0]["ust"] - h.ds[0]["alt"] - 1e-6),
    ("trade kartı", r"en çok (?P<en>[\d.,]*\d) · stop (?P<s>[\d.,]*\d) · satış (?P<h1>[\d.,]*\d) / (?P<h2>[\d.,]*\d)\.", lambda h, m: _trade_karti(h, m)),
    ("planın satış yerleri", r"planın satış yerleri " + N + " ve " + N, lambda h, m: any(_esit(sayi(m[1]), q[2]) and _esit(sayi(m[2]), q[3]) for q in _planlari(h)) and sayi(m[1]) > h.f),
    ("fiyat kaçtı", r"fiyat kaçtı, " + N + " altına inmesi", lambda h, m: h.f > sayi(m[1]) - h.pay),
    ("aralığın yeri", r"Fiyat şu an (alış tarafında|satış tarafında|ortada)", lambda h, m: bool(h.ds and h.dr) and (lambda k: k <= .26 if m[1].startswith("alış") else k >= .74 if m[1].startswith("satış") else .24 <= k <= .76)((h.f - h.ds[0]["alt"]) / (h.dr[0]["ust"] - h.ds[0]["alt"]))),
    ("aralık bozulur", N + r" altında kapanırsa aralık bozulur", lambda h, m: bool(h.ds) and _esit(sayi(m[1]), h.ds[0]["alt"])),
    ("kırılım yalancı", r"(?P<t>\d\d\.\d\d) günü kırılan (?P<p>[\d.,]+) direncinin üstünde kalamadı, ilk 5 günde altında kapanış geldi", _kirilim_hali("yalanci")),
    ("kırılım bozuldu", r"(?P<t>\d\d\.\d\d) günü kırılan (?P<p>[\d.,]+) direncinin yeniden altına indi", _kirilim_hali("bozuldu")),
    ("kırılım şüpheli", r"(?P<t>\d\d\.\d\d) günü kırılan (?P<p>[\d.,]+) direncinin altında bir kez kapanış geldi", _kirilim_hali("yeniden")),
    ("kırılım gün içinde altta", r"(?P<t>\d\d\.\d\d) günü kırılan (?P<p>[\d.,]+) direncinin şu an altında", _kirilim_hali("gun_alti")),
    ("kırılım denemede", r"(?P<p>[\d.,]+) direnci (?P<t>\d\d\.\d\d) günü kırıldı; (?:5 günlük denemenin (?P<g>\d)\. günü geride|5 günlük deneme yeni başlıyor)", _kirilim_hali("sag")),
    ("kırılım tuttu", r"(?P<p>[\d.,]+) direnci (?P<t>\d\d\.\d\d) günü kırıldı, sonraki (?P<g>\d+) günde altında kapanış gelmedi", _kirilim_hali("sag")),
    ("bugün üstüne çıktı", r"fiyat bugün " + N + r" üstüne çıktı", lambda h, m: h.f > sayi(m[1]) - h.pay and h.c.iloc[-2] <= sayi(m[1]) + h.pay),
    ("kırılım hacmi", r"kırıldığı gün ortalamanın " + N + r" katıydı; ([^.]+)", _kirilim_hacmi),
    ("kırılım yeri", r"(?:Sıradaki|Beklenen) kırılım yeri " + N, lambda h, m: h.f <= sayi(m[1]) + h.pay and (any(_esit(sayi(m[1]), b["ust"]) for b in h.dr) or any(q and _esit(sayi(m[1]), q["tetik"]) for q in (h.a["senaryo"]["kirilim"],)))),
    ("zararı sınırla", r"\*\*Zararı sınırla:\*\* " + N + r" altında [^;]*(?:; sıradaki yer " + N + ")?", _kutu_satim),
    ("elinde destek yok", r"\*\*Zararı sınırla:\*\* altta kayıtlı destek yok", lambda h, m: not h.ds),
    ("bütün ortalamalar altta", r"^Bütün ortalamaların üstünde", lambda h, m: all(h.f >= v * .999 for k, v in h.o["ort"].items() if k not in ("BBU", "BBL"))),
    ("bütün ortalamalar tepede", r"ortalamaların hepsi tepesinde", lambda h, m: all(h.f <= v * 1.001 for k, v in h.o["ort"].items() if k not in ("BBU", "BBL"))),
    ("arada sıkışık", r"arasında sıkışık|arasına sıkışmış|^Hemen altında .* hemen üstünde|iki yana da yeri az", lambda h, m: _yakin_mi(h, h.ds, -1) and _yakin_mi(h, h.dr, 1)),
    ("direncin dibinde", r"(?:direncinin|dirence)(?: çok yakın| dibinde)", lambda h, m: _yakin_mi(h, h.dr, 1)),
    ("desteğin üstünde", r"desteğinin hemen üstünde|desteğe çok yakın", lambda h, m: _yakin_mi(h, h.ds, -1)),
    ("yakında bölge yok", r"^Hemen yanında bir bölge yok", lambda h, m: not (h.ds and h.f - h.ds[0]["ust"] <= min(.7 * h.at, .029 * h.f)) and not (h.dr and h.dr[0]["alt"] - h.f <= min(.7 * h.at, .029 * h.f))),
    ("ilk uyarı", N + r" altında kapanış ilk uyarı", lambda h, m: _ilk_uyari(h, sayi(m[1]))),
    ("görüş", r"(?:görüşüm|görüşüm ise) " + N + r" üstünde kapanışla (değişir|yumuşar)", lambda h, m: _gorus(h, sayi(m[1]), m[2])),
    ("görüşü değiştirir", N + r" üstünde günlük kapanış ana görüşü (değiştirir|yumuşatır)", lambda h, m: _gorus(h, sayi(m[1]), "değişir" if m[2] == "değiştirir" else "yumuşar")),
    ("yukarı koşul", N + r" üstünde (?:hacimli )?kapanış gelirse bakılacak yer " + N, lambda h, m: h.f < sayi(m[1]) < sayi(m[2])),
    ("aşağı koşul", N + r" altında kapan[^,.;]*, sonraki destek " + N, lambda h, m: sayi(m[2]) < sayi(m[1]) <= h.f + h.pay),
    ("aşağı koşul (anlatım)", N + r" altında kapanırsa bakacağım sonraki destek " + N, lambda h, m: sayi(m[2]) < sayi(m[1]) <= h.f + h.pay),
    ("alım yeri", r"alım yeri \d|alıcı aranacak yer|Peşinden koşmam|Fiyat beklediğim yerde|alım yerini beklemek", lambda h, m: any(p["kod"] == "cekilme" for p in h.plan)),
    ("izlenecek yakın yer", r"izlenecek yakın yer|alıcı çıkar mı diye izlerim", lambda h, m: any(p["kod"] == "yakin" for p in h.plan)),
    ("kırılım beklenir", r"kırılım onayını beklemek", lambda h, m: any(p["kod"] == "yukari" for p in h.plan)),
    ("değer bir yer yok", r"kazancı riskine değen bir (?:alım yeri|yer|plan) yok", lambda h, m: not h.plan),
    ("stop", r"(?<!Bu )[Ss]top " + N + r"(?![\d.,]*(?:–| desteğinin))", lambda h, m: _plan_stop(h, sayi(m[1]))),
    ("30 haftalık ortalama", r"Son haftalık kapanış " + N + r", 30 haftalık ortalamanın \(" + N + r"\) (üstünde|altında)",
     lambda h, m: _esit(sayi(m[1]), float(h.hafta().iloc[-1])) and _esit(sayi(m[2]), float(h.hafta().iloc[-30:].mean())) and (h.hafta().iloc[-1] > h.hafta().iloc[-30:].mean()) == (m[3] == "üstünde")),
    ("uzun vade 7 şart", r"7 şartından (\d) tanesi", lambda h, m: h.yedi_sart() == int(m[1])),
    ("bir yılın zirvesi ve dibi", r"Son bir yılın zirvesi " + N + r" .*dibi " + N, lambda h, m: _esit(sayi(m[1]), float(h.a["x"]["High"].iloc[-252:].max())) and _esit(sayi(m[2]), float(h.a["x"]["Low"].iloc[-252:].min()))),
    ("yukarı kilit", r"Yukarıda " + N + r"\*?\*? \(%[^)]*\) üstünde günlük kapanış → " + N, lambda h, m: h.f < sayi(m[1]) < sayi(m[2])),
    ("yukarıda engel kalmaz", r"Yukarıda " + N + r"\*?\*? \(%[^)]*\) üstünde günlük kapanış → üstte kayıtlı engel kalmaz", lambda h, m: h.f < sayi(m[1]) and not any(b["alt"] > sayi(m[1]) + h.pay for b in h.dr)),
    ("aşağıda ilk uyarı", r"Aşağıda " + N + r"\*?\*? \(%[^)]*\) altında günlük kapanış: ilk uyarı", lambda h, m: _ilk_uyari(h, sayi(m[1]))),
    ("sıradaki yer planın alış yeri", N + r"(?: \(%−[\d,]+\))? \(planın alış yeri\)", lambda h, m: any(_esit(sayi(m[1]), q[0]) for q in _planlari(h))),
    ("alış yeri uyarının altında", r"Aşağıda " + N + r"\*?\*? .*; planın alış yeri " + N + " bunun altında", lambda h, m: sayi(m[2]) < sayi(m[1]) and any(_esit(sayi(m[2]), q[0]) for q in _planlari(h))),
    ("görüş aşağıda", r"Görüş " + N + r" altında günlük kapanışla (değişir|zayıflar)", _gorus_alt),
    ("aşağı kilit", r"Aşağıda " + N + r"\*?\*? \(%[^)]*\) altında günlük kapanış: [^;.→]* → " + N, lambda h, m: sayi(m[2]) < sayi(m[1]) <= h.f + h.pay and not any(sayi(m[2]) + h.pay < b["ust"] < sayi(m[1]) - h.pay for b in h.ds)),
    ("uzaktaki kayıtlı yer", N + r"[^;]*altında [^;]*; altında yakın destek yok, kayıtlı ilk yer " + N + r" \(%−" + N + r"\)", _uzak_destek),
    ("aşağıda destek yok", r"Aşağıda " + N + r"\*?\*? \(%[^)]*\) [^;.]*; altında kayıtlı destek yok", lambda h, m: not any(b["ust"] < sayi(m[1]) - h.pay for b in h.ds)),
    ("dünkü fiyat geçildi", r"kapanış " + N + r" seviyesinin (üstüne|altına) geçti", lambda h, m: (h.f - sayi(m[1])) * (1 if m[2] == "üstüne" else -1) > -h.pay),
    ("dünkü fiyat geçilmedi", r"(Yukarıdaki|Aşağıdaki) fiyat dün " + N + r" idi, [^:]*: (?:fiyat|yeni günün|[\d.,]+ haritada|araya daha)", lambda h, m: (h.f - sayi(m[2])) * (1 if m[1] == "Yukarıdaki" else -1) <= h.pay),
    ("büyük resim ana yönle ters", r"büyük resim aylık ve haftalık ortalamalardan okunur ve (yukarı|aşağı); karardaki ana yön .* ve (yukarı|aşağı)", lambda h, m: _buyuk_resim(h) == (1 if m[1] == "yukarı" else -1) and m[1] != m[2] and (h.f > float(h.sma(200).iloc[-1]) or m[2] == "aşağı")),
    ("dünkü yere yaklaştı", r"fiyat " + N + r" yerine çok yaklaştı", lambda h, m: abs(h.f - sayi(m[1])) <= .8 * h.at),
    ("araya yakın yer girdi", r"dün " + N + r" idi, artık " + N + r": araya daha yakın", lambda h, m: abs(sayi(m[2]) - h.f) < abs(sayi(m[1]) - h.f)),
    ("dünkü yer haritada", r": " + N + r" haritada duruyor", lambda h, m: any(abs(v - sayi(m[1])) <= .26 * h.at for b in h.ds + h.dr for v in (b["alt"], b["ust"]))),
    ("kutu alım", r"\*\*Alım \([^)]*\):\*\* (?:şart geldi|(?P<t>[\d.,]*\d) .*?), ertesi açılışta en çok (?P<en>[\d.,]*\d); \*\*stop\*\* (?P<stop>[\d.,]*\d); \*\*satım\*\* yarısı (?P<h1>[\d.,]*\d), kalanı (?P<h2>[\d.,]*\d)", _kutu_plan),
    ("yolda ilk direnç", r"en çok (?P<en>[\d.,]*\d); .*yarısı (?P<h1>[\d.,]*\d), .*yolda önce " + N + "(?:–" + N + r")? direnci var", _yolda),
    ("kutu alım yok", r"\*\*Alım:\*\* şu an yok", lambda h, m: not h.plan),
    ("kutu satım", r"\*\*Satım \(elinde varsa\):\*\* " + N + r" altında [^;]*(?:; sıradaki yer " + N + ")?", _kutu_satim),
    ("kutu görüş", r"\*\*Alım:\*\* şu an yok\. " + N + r" üstünde", lambda h, m: _gorus_yeri(h, sayi(m[1]))),
    ("uzak dur kalkar", r"(?:[Uu]zak dur|[Aa]şağı yön) uyarısı " + N + r" üstünde (?:günlük )?kapanışla kalkar", _uzak_kalkar),
    ("ana görüş fiyatı", N + r" üstünde günlük kapanış ana görüşü", lambda h, m: _gorus_yeri(h, sayi(m[1]))),
    ("yeni uç", r"(yeni dip|yeni zirve|son günlerin yeni dibi|son günlerin yeni zirvesi), henüz sınanmadı", _yeni_uc),
    ("hiç işlem görmemiş yer", N + "(?:–" + N + r")? \(henüz sınanmadı\)", lambda h, m: _islemsiz(h, sayi(m[1]), sayi(m[2] or m[1]))),
    ("kutu uzaklık", r"Burası uzak: bugünkü fiyatın %" + N + " (üstünde|altında)", lambda h, m: any(abs(100 * abs(p["tetik"] / h.f - 1) - sayi(m[1])) <= .6 and (p["tetik"] > h.f) == (m[2] == "üstünde") for p in h.plan)),
    ("kutu bölgeler", r"\*\*(Destek|Direnç):\*\* ((?:önce )?\d.*)", _kutu_bolge),
    ("Bollinger ucu", r"Bollinger (üst|alt) bandına \(" + N + r"\) dayandı", lambda h, m: abs(h.f - float((h.sma(20) + (2 if m[1] == "üst" else -2) * h.c.rolling(20).std(ddof=0)).iloc[-1])) <= .11 * h.at),
    ("son gün hacmi", r"hacim desteği son gün geldi: olağanın " + N + r" katı", lambda h, m: h.degisim > 0 and abs(h.v.iloc[-1] / h.v.iloc[-21:-1].mean() - sayi(m[1])) <= .06),
    ("hesap hedefi", N + r"(?: ve " + N + r")? direnç değil, uzaklık hesabıdır", lambda h, m: not any(b["alt"] - min(h.pay, .09 * h.at) <= sayi(v) <= b["ust"] + min(h.pay, .09 * h.at) for v in m.groups() if v for b in h.dr)),
    ("Bollinger üstü", r"Bollinger üst bandının .* dışında", lambda h, m: h.f > float((h.sma(20) + 2 * h.c.rolling(20).std(ddof=0)).iloc[-1])),
    ("Bollinger altı", r"Bollinger alt bandının .* dışında", lambda h, m: h.f < float((h.sma(20) - 2 * h.c.rolling(20).std(ddof=0)).iloc[-1])),
    ("60 günün zirvesi", r"son 60 günün zirvesinden %" + N + r" aşağıda", lambda h, m: _pct(m, h.f / float(h.a["x"]["High"].iloc[-60:].max()) - 1)),
    ("kısa ortalamaların altında", r"ama (?:şu an )?kısa ortalamalarının altında", lambda h, m: h.f < min(float(h.sma(20).iloc[-1]), float(h.sma(50).iloc[-1]))),
    ("erken uyarı", r"\*\*Erken uyarı:\*\* fiyat 20 ve 50 günlük ortalamasının altında ama ana yön hâlâ yukarı", lambda h, m: float(h.sma(200).iloc[-1]) < h.f < min(float(h.sma(20).iloc[-1]), float(h.sma(50).iloc[-1])) and not h.uzak_dur),
    ("ağır basan hamle", r"son haftalarda (yukarı|aşağı) hamleler ağır basıyor", lambda h, m: _hamle(h)[1] * (1 if m[1] == "yukarı" else -1) > -1e-6),
    ("trend güçlü değil", r"ama trend güçlü değil", lambda h, m: _hamle(h)[0] < 25 + 1e-6),
    ("plan adedi", r"En çok " + N + r" lot; " + N + r" fiyatından girilse bile kayıp yaklaşık " + N, lambda h, m: _adet(h, sayi(m[1]), sayi(m[3]), sayi(m[2]))),
    ("sermayeye göre adet", r"planında en çok " + N + r" lot; stop çalışırsa kayıp yaklaşık " + N, lambda h, m: _adet(h, sayi(m[1]), sayi(m[2]))),
    ("adet yazılmaz", r"Şimdi adet yazılmaz", lambda h, m: any(p.get("lot_tam") and not p["lot"] for p in h.plan)),
    ("olağan aralık", r"olağan aralık " + N + "–" + N, _aralik),
    ("satış yeri aralığın üstünde", r"Kısa plandaki satış yeri (.+?) bunun üstünde", _aralik_ustu),
    ("iki kilit fiyatın arası", N + r" ile " + N + r" arasında kapandıkça", lambda h, m: sayi(m[1]) - h.pay <= h.f < sayi(m[2])),
    ("bugün geçilmedi", r"bugün en yüksek " + N + r" oldu; " + N + r" daha geçilmedi", lambda h, m: _esit(sayi(m[1]), _bugun(h, "High")) and _bugun(h, "High") <= sayi(m[2]) + h.pay),
    ("bugün inmedi", r"bugün en düşük " + N + r" oldu; " + N + r" fiyatına daha inmedi", lambda h, m: _esit(sayi(m[1]), _bugun(h, "Low")) and _bugun(h, "Low") >= sayi(m[2]) - h.pay),
    ("gün içinde geçildi", r"gün içinde " + N + r" geçildi, fiyat şu an üstünde", lambda h, m: h.f > sayi(m[1]) - h.pay),
    ("geçildi ama altında", r"bugün " + N + r" geçildi ama fiyat şu an altında", lambda h, m: _bugun(h, "High") >= sayi(m[1]) - h.pay and h.f <= sayi(m[1]) + h.pay),
    ("bugün indi", r"bugün " + N + r" fiyatına indi", lambda h, m: _bugun(h, "Low") <= sayi(m[1]) + h.pay),
    ("indi, yükselişle üstünde", r"bugün " + N + r" fiyatına indi, şu an yükselişle üstünde", lambda h, m: h.f > sayi(m[1]) - h.pay and h.f > _bugun(h, "Open") - h.pay),
    ("dünkü stopun altında", r"fiyat plandaki stopun \(" + N + r"\) altında", lambda h, m: h.f < sayi(m[1]) + h.pay),
    ("trade satırı", r"\*\*Alış\*\* (?:en çok |[\d.,]*\d–|[\d.,]*\d üstü, en çok )(?P<en>[\d.,]*\d) · \*\*Stop\*\* (?P<s>[\d.,]*\d) \(%−(?P<ys>[\d.,]*\d)\) · \*\*Satış\*\* (?P<h1>[\d.,]*\d) \(%\+(?P<y1>[\d.,]*\d)\) ve (?P<h2>[\d.,]*\d) \(%\+(?P<y2>[\d.,]*\d)\)", _trade_satiri),
    ("şimdi alınırsa", r"\*\*Şimdi \(" + N + r"\) alınırsa:\*\* 1 \S+ riske " + N, _simdi_alinirsa),
    ("alış bölgesinde", r"fiyat alış bölgesinde ama onay yok", lambda h, m: any(q[1] < h.f < q[2] for q in _planlari(h))),
    ("stop desteğin içinde", r"stop " + N + "(?:–" + N + r")? desteğinin içinde, desteğin altı " + N, _stop_icinde),
    ("yer son gün oluştu", r"bu yer son gün oluştu", _yeni_yer),
    ("kısaca kırılım", N + r" (?:hacimle )?(?:geçilmeden alım yok; geçerse|geçilirse) bakacağım yer " + N, lambda h, m: h.f <= sayi(m[1]) + h.pay and any(_esit(sayi(m[1]), p["tetik"]) and _esit(sayi(m[2]), p["h1"]) for p in h.plan if p["kod"] == "yukari")),
    ("kısaca ikinci yol", r"geçilmezse " + N + " civarından dönüş beklerim", lambda h, m: any(_esit(sayi(m[1]), q[0]) for q in _planlari(h)) and not any(_esit(sayi(m[1]), p["tetik"]) for p in h.plan if p["kod"] == "yukari")),
    ("kısaca kovalamam", r"Kovalamam, " + N, lambda h, m: any(_esit(sayi(m[1]), q[0]) and h.f > q[0] for q in _planlari(h))),
    ("kısaca alış yeri", r"(?:Fiyat alış yerinde, ama|Fiyat alış yerinde ama çok hızlı yükseldi;) " + N + " civarın", lambda h, m: any(_esit(sayi(m[1]), q[0]) and q[1] < h.f < q[2] for q in _planlari(h))),
    ("kısaca plan altı", N + r" üstüne dönmeden bu plan çalışmaz", lambda h, m: any(_esit(sayi(m[1]), q[0]) and h.f <= q[1] + h.pay for q in _planlari(h))),
    ("kısaca şart geldi", r"Şart geldi; " + N + r" üstünde açılırsa kovalamam", lambda h, m: any(q[0] <= sayi(m[1]) + h.pay < q[3] for q in _planlari(h))),
    ("kısaca sinyal yok", r"Alım sinyali yok(?:; " + N + r" üstünde kapanmadan yeniden bakmam)?", lambda h, m: not _planlari(h) and (m[1] is None or _gorus_yeri(h, sayi(m[1])) or _uzak_kalkar(h, m))),
    ("kısaca elinde", r"Elimde olsa " + N + r" altındaki kapanışta yeniden düşünürdüm", _kisaca_elinde),
    ("fiyat bölgenin içinde", r"Fiyat " + N + "–" + N + r" bölgesinin içinde", lambda h, m: bool(h.ds and h.dr) and _esit(sayi(m[1]), h.ds[0]["alt"]) and _esit(sayi(m[2]), h.dr[0]["ust"]) and h.dr[0]["alt"] - h.ds[0]["ust"] < .36 * h.at),
    ("fırsat gözlemi", r"Alım sebepleri (\d)/8: fırsat gözlemi", lambda h, m: int(m[1]) >= 4 and int(m[1]) == len(h.a["sebep"]["var"])),
    ("alım sebebi sayısı", r"Alım sebepleri (\d)/8(, fırsat gözlemi):\*\* ([^.]+)\.", _sebep_say),
    ("destekten döndü", GUNU + N + r" desteğinden", _sebep_destek),
    ("direnci hacimle geçti", GUNU + N + r" üstüne, hacim " + N + r" kat", _sebep_kirilim),
    ("alıcı günü", GUNU + r"%\+" + N + ", hacim " + N + " kat", _sebep_alici),
    ("ortalamaların üstüne çıktı", r"20 ve 50 günlük ortalamasının üstüne çıktı", lambda h, m: h.f > max(float(h.sma(20).iloc[-1]), float(h.sma(50).iloc[-1])) - h.pay),
    ("satış yoruldu", r"RSI son 10 günde en düşük " + N + ", şimdi " + N, _sebep_rsi),
    ("dipler", r"Dipler yükseliyor:\*\* son iki dip " + N + " ve " + N, _sebep_dip),
    ("endeksten iyi", r"20 günde " + N + r" puan önde", _endeks_farki),
    ("borsanın güçlü günü", r"BIST 100 " + GUNU + r"%\+" + N, _endeks_gunu),
    ("yılın zirvesi", r"son bir yılın zirvesinde", lambda h, m: h.f >= .985 * float(h.a["x"]["High"].tail(250).max())),
)]


def hatalar(metin: str, a: dict, h: _Ham | None = None) -> list[tuple[str, str]]:
    """[(kural adı, cümle)] — ham veriyle uyuşmayan cümleler."""
    h = h or _Ham(a)
    out = []
    for c in BOL.split(metin):
        for ad, kalip, dogru in KURAL:
            for m in kalip.finditer(c):
                if not dogru(h, m):
                    out.append((ad, c))
                    break
    return out


def suz(metin: str, a: dict, h: _Ham) -> str:
    kotu = hatalar(metin, a, h)
    if not kotu:
        return metin
    kayit = a.setdefault("cumle_hatasi", [])
    kayit += [q for q in ({"kural": ad, "cumle": c} for ad, c in kotu) if q not in kayit]
    at = {c for _, c in kotu}
    return " ".join(c for c in BOL.split(metin) if c not in at)


def _gez(o, a, h):
    return suz(o, a, h) if isinstance(o, str) else [_gez(q, a, h) for q in o] if isinstance(o, list) else tuple(_gez(q, a, h) for q in o) if isinstance(o, tuple) \
        else {k: _gez(v, a, h) for k, v in o.items()} if isinstance(o, dict) else o


def dogrula(islev):
    """Metin üreten işlevin çıktısını denetler: tutmayan cümle atılır ve kaydedilir."""
    @wraps(islev)
    def sar(a, *k, **kw):
        o = islev(a, *k, **kw)
        return _gez(o, a, _Ham(a)) if a["gecerli"] else o
    return sar
