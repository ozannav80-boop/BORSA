"""İyi şirket + ucuz fiyat, üstüne teknik alım yeri: ABD (PLAN.md 60, T18 ve T19, ön kayıtlı). Önce: python -m olcum.birlesik_veri evren|sec|fiyat

python -m olcum.birlesik_testi hazirla   ay sonlarında o günün bilgisiyle evren, tablo, karne
python -m olcum.birlesik_testi olc       portföyler, geçme şartları, RAPOR_51
python -m olcum.birlesik_testi rapor     raporu kayıtlı sonuçtan yeniden yazar
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from bilanco import abd, karne as K, olcu, sec
from bilanco.evren import SEKTOR_TR
from olcum.birlesik_veri import KLASOR

KOK = Path(__file__).resolve().parent
CIKTI, RAPOR = KOK / "sonuclar" / "birlesik.json", KOK / "RAPOR_51_BIRLESIK.md"
ILK, EN_BUYUK, SAPMA, BAYAT = "2012-01-31", 300, .30, 200
TUT, BEKLE, MASRAF, HATALI = 126, 63, .0015, .75
DONEM = (("2012–2016", 2012, 2016), ("2017–2021", 2017, 2021), ("2022–2026", 2022, 2026))
KATKI = .0010
UCUZ_IYI = K.IYI_UCUZ


@lru_cache(maxsize=1)
def evren_() -> dict:
    return json.loads((KLASOR / "evren.json").read_text(encoding="utf-8"))


def fiyat_oku(s: str) -> pd.DataFrame:
    return pd.read_parquet(KLASOR / "fiyat" / f"{s}.parquet")


def ay_sonlari(ix: pd.DatetimeIndex) -> list[pd.Timestamp]:
    """Tamamlanmış ayların son işlem günleri."""
    g = pd.Series(ix, index=ix).groupby(ix.to_period("M")).last()
    return [t for t in g if t >= pd.Timestamp(ILK) and t.to_period("M") < ix[-1].to_period("M")]


# ---------- 1. o günkü piyasa değeri ----------
def pay_sayisi(pay: list, etiket: str, bilinen: str) -> tuple[float, str] | None:
    """bilinen gününden önce verilmiş en yeni pay sayısı ve veriliş günü; aynı dönemde en kısa süreli (çeyreklik) ortalama."""
    z = [p for p in pay if p[0] == etiket and p[2] < bilinen and p[3]]
    if not z:
        return None
    p = max(z, key=lambda q: (q[1], q[2], q[4] or ""))
    return float(p[3]), p[2]


def bolunme(x: pd.DataFrame, gun: str) -> float:
    """gun'den sonraki bölünmelerin çarpımı: eski pay sayısı bugünkü (düzeltilmiş) fiyatın birimine çevrilir."""
    b = x["Stock Splits"]
    b = b[(b.index > pd.Timestamp(gun)) & (b > 0)]
    return float(b.prod()) if len(b) else 1.0


def degerler(s: str) -> dict | None:
    """{ay sonu: piyasa değeri}. Bugünkü değeri Yahoo'nunkinden %30'dan çok sapan şirket çıkar."""
    p, e = pickle.loads((KLASOR / "sec" / f"{s}.pkl").read_bytes()), evren_()[s]
    if not (KLASOR / "fiyat" / f"{s}.parquet").exists() or not p["ham"].get("Assets") or not e["piyasa"]:
        return None
    x = fiyat_oku(s)
    son = float(x["Close"].iloc[-1])
    for et in ("WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic", "dei"):
        n = pay_sayisi(p["pay"], et, "2999")
        if n and abs(n[0] * bolunme(x, n[1]) * son / e["piyasa"] - 1) <= SAPMA:
            d = {}
            for t in ay_sonlari(fiyat_oku("SPY").index):
                if t in x.index and (q := pay_sayisi(p["pay"], et, f"{t:%Y-%m-%d}")):
                    d[t] = q[0] * bolunme(x, q[1]) * float(x.at[t, "Close"])
            return dict(sembol=s, cik=p["cik"], deger=d)
    return None


# ---------- 2. o günkü tablo ----------
def tablo(ham: dict, tur: str, sektor: str, bilinen: str) -> dict | None:
    """Panelin SEC tablosu, yalnız bilinen gününden önceki bildirimlerle ve Yahoo'nun tamamladığı satırlar olmadan."""
    t = sec.kur(ham, tur, bilinen)
    if t is None:
        return None
    t = abd._sec_ile(dict(tur=tur, sektor=sektor, ceyrek=None, donem={}, son12={}, guncel={}, cb={}, endeksli=False, para="USD"), t)
    for z in (t["guncel"], *t["donem"].values()):
        z.pop("imtiyazli", None)
    return t


def olculer(arg: tuple) -> list[tuple]:
    s, aylar = arg
    p, e = pickle.loads((KLASOR / "sec" / f"{s}.pkl").read_bytes()), evren_()[s]
    verilis = sorted({f["filed"] for v in p["ham"].values() for f in v["units"]["USD"]})
    out, once, o = [], None, None
    for t, piyasa in aylar:
        b = f"{t:%Y-%m-%d}"
        n = int(np.searchsorted(verilis, b))                                      # b'den ÖNCE verilmiş bildirim günlerinin sayısı
        if n != once:
            once, o = n, None
            try:
                tb = tablo(p["ham"], e["tur"], e["sektor"], b)
                if tb is not None:
                    o = olcu.hesapla(tb)
                    o.update(azinlik=tb["guncel"].get("azinlik"), ceyrek=tb["ceyrek"])
            except (KeyError, ZeroDivisionError, TypeError, ValueError) as h:
                o = dict(hata=f"{type(h).__name__}: {h}")
        if o is None or "hata" in o:
            out.append((t, s, o))
        elif (t - pd.Timestamp(o["ceyrek"])).days <= BAYAT:                       # aylardır tablo vermeyen şirket o ay ölçülmez
            out.append((t, s, {**o, "piyasa": piyasa, "sektor": e["sektor"], "kol": SEKTOR_TR[e["sektor"]]}))
    return out


# ---------- 3. o ayın karnesi ----------
def ay_karnesi(arg: tuple) -> list[dict]:
    t, kay = arg
    hepsi, out = {k: K.carpanli(o) for k, o in kay.items()}, []
    for s, o in kay.items():
        c = olcu.carpan(o, o["piyasa"])
        z = K.karne(s, o, c, K.baglam(s, o, c, hepsi, False, o["kol"], para="$", buyume_donemi="Son çeyrekte"))
        f = next(q for q in z["sorular"] if q["kod"] == "fiyat")
        out.append(dict(t=t, s=s, baslik=z["sonuc"][0], iyi=z["sonuc"][0].startswith("İyi şirket"), ucuz=f["sayi"] == "ucuz", kalite=z["puan"]["kalite"], puan=z["puan"]["puan"], f=(o.get("f") or {}).get("puan"), sektor=o["sektor"]))
    return out


def hazirla() -> None:
    z0, L = time.time(), sorted(p.stem for p in (KLASOR / "sec").glob("*.pkl"))
    with ProcessPoolExecutor(12) as ex:
        v = [q for q in ex.map(degerler, L, chunksize=20) if q]
        d = pd.DataFrame([dict(s=q["sembol"], cik=q["cik"][0], t=t, m=m) for q in v for t, m in q["deger"].items()])
        d = d.sort_values(["t", "m", "s"], ascending=[True, False, True]).drop_duplicates(["t", "cik"])      # aynı şirketin iki payı
        d = d.groupby("t").head(EN_BUYUK)
        print("pay sayısı güvenilen", len(v), "/", len(L), "| ayda", int(d.groupby("t").size().median()), f"| {time.time() - z0:.0f} sn", flush=True)
        r = [q for l in ex.map(olculer, [(s, list(zip(g["t"], g["m"]))) for s, g in d.groupby("s")], chunksize=4) for q in l]
        print("hata", pd.Series([q[2]["hata"] for q in r if q[2] and "hata" in q[2]]).value_counts().head(5).to_dict(), "tablosuz", sum(q[2] is None for q in r), "ölçülen", sum(bool(q[2]) and "hata" not in q[2] for q in r), f"| {time.time() - z0:.0f} sn", flush=True)
        ay: dict = {}
        for t, s, o in r:
            if o and "hata" not in o:
                ay.setdefault(t, {})[s] = o
        k = pd.DataFrame([q for l in ex.map(ay_karnesi, sorted(ay.items()), chunksize=2) for q in l])
    k.to_parquet(KLASOR / "karne.parquet")
    print("satır", len(k), "ay", k["t"].nunique(), "ayda şirket", int(k.groupby("t").size().median()), "| iyi+ucuz ayda", k[k["baslik"] == UCUZ_IYI].groupby("t").size().describe()[["min", "50%", "max"]].to_dict(), f"| {time.time() - z0:.0f} sn")


# ---------- 4. teknik okumalar ----------
def teknik_is(arg: tuple) -> list[tuple]:
    """(hisse, [ay sonu]) -> [(hisse, ay sonu, ana yön, alım gününün sırası ya da None)]. Alım: şart i. günde kapanışla tamamlanır, i + 1 açılışında girilir."""
    from kurum import karar as KR, pazar, teknik as T
    s, aylar = arg
    pazar.ayarla("abd")
    x = T.hazirla(fiyat_oku(s)[["Open", "High", "Low", "Close", "Volume"]])
    oku, out = lru_cache(maxsize=None)(lambda i: T.oku(x, i)), []
    for t in aylar:
        i, gir = int(x.index.get_loc(t)), None
        if i < 260:
            out.append((s, t, 0, None))
            continue
        for j in range(i, min(i + BEKLE, len(x) - 1)):
            if KR.karar(oku(j), oku(j - 1), 100)["karar"] == "AL":
                gir = j + 1
                break
        out.append((s, t, int(T.yon(x, i)[0]), None if gir is None else str(x.index[gir].date())))
    return out


# ---------- 5. portföy ----------
class Fiyatlar:
    """Temettü ve bölünme düzeltilmiş açılış/kapanış getirileri; bir günde %75'ten çok oynayan hisse-ay geçersiz."""

    def __init__(self, hisseler: list[str]):
        self.spy = fiyat_oku("SPY")["Adj Close"]
        self.ix = self.spy.index
        c, o = {}, {}
        for s in hisseler:
            x = fiyat_oku(s)
            c[s], o[s] = x["Adj Close"], x["Open"] * x["Adj Close"] / x["Close"]
        c, o = (pd.DataFrame(q).reindex(self.ix) for q in (c, o))
        r = c.ffill().pct_change(fill_method=None)
        kotu = (r.abs() > HATALI).groupby(self.ix.to_period("M")).transform("any")
        self.r, self.gir = r.mask(kotu).to_numpy(), (c / o - 1).mask(kotu).to_numpy()
        self.sut = {s: i for i, s in enumerate(c.columns)}
        self.spy_r = self.spy.pct_change().to_numpy()

    def dilim(self, t: pd.Timestamp, secim: list[tuple[str, int | None]]) -> tuple[int, np.ndarray]:
        """t ay sonunda seçilenler. secim: (hisse, giriş gününün sırası; None = hiç alınmadı, SPY'de kalır). Dönüş: (ilk gün, günlük getiriler)."""
        b = int(self.ix.get_loc(t)) + 1
        s = min(b + TUT - 1, len(self.ix) - 1)
        n = s - b + 1
        if not secim:
            return b, self.spy_r[b:s + 1].copy()
        R = np.empty((n, len(secim)))
        for j, (h, g) in enumerate(secim):
            q = self.spy_r[b:s + 1].copy()
            if g is not None and g <= s:
                k = g - b
                q[k:] = self.r[g:s + 1, self.sut[h]]
                q[k] = self.gir[g, self.sut[h]] - MASRAF
                if s == b + TUT - 1:
                    q[-1] -= MASRAF
            R[:, j] = q
        v, out = np.ones(len(secim)), np.empty(n)
        for i in range(n):                                                        # al ve tut: ağırlık günlük değerle kayar; geçersiz gün iki yandan da çıkar
            m = np.isfinite(R[i])
            out[i] = (v[m] * R[i][m]).sum() / v[m].sum() if m.any() else 0.0
            v[m] *= 1 + R[i][m]
        return b, out

    def aylik(self, dilimler: list[tuple[int, np.ndarray]]) -> pd.Series:
        """Üst üste binen dilimlerin günlük ortalaması -> aylık getiri."""
        t, n = np.zeros(len(self.ix)), np.zeros(len(self.ix))
        for b, r in dilimler:
            t[b:b + len(r)] += r
            n[b:b + len(r)] += 1
        g = pd.Series(np.divide(t, n, out=np.full(len(t), np.nan), where=n > 0), index=self.ix).dropna()
        return (1 + g).groupby(g.index.to_period("M")).prod() - 1


def dusus(r: pd.Series) -> float:
    e = np.r_[1.0, (1 + r).cumprod().to_numpy()]
    return float((e / np.maximum.accumulate(e) - 1).min())


def aralik(f: np.ndarray, blok: int = 6, n: int = 5000) -> tuple[float, float]:
    """Aylık farkın ortalaması için %90 aralık: altı aylık bloklar (dilimler altı ay üst üste biniyor)."""
    rng, N = np.random.default_rng(0), len(f)
    b = rng.integers(0, N, size=(n, int(np.ceil(N / blok))))
    o = f[(b[:, :, None] + np.arange(blok)) % N].reshape(n, -1)[:, :N].mean(axis=1)
    return float(np.quantile(o, .05)), float(np.quantile(o, .95))


def donemler(r: pd.Series) -> list[float]:
    return [float(r[(r.index.year >= a) & (r.index.year <= b)].mean()) for _, a, b in DONEM]


def t18(st: pd.Series, ev: pd.Series, spy: pd.Series, ortanca: float) -> dict:
    """PLAN.md 60 T18 şartının birebir kodu."""
    fe, fs = donemler(st - ev), donemler(st - spy)
    alt, ust = aralik((st - ev).to_numpy())
    g = all(v > 0 for v in fe + fs) and ortanca >= 10 and dusus(st) >= dusus(spy) - .05
    return dict(evrene_gore=fe, spye_gore=fs, aralik=[alt, ust], ortanca_hisse=ortanca, dusus=dusus(st), dusus_evren=dusus(ev), dusus_spy=dusus(spy), sonuc="GEÇMEDİ" if not g else "GEÇTİ" if alt > 0 else "ZAYIF GEÇTİ")


def t19(y: pd.Series, st: pd.Series) -> dict:
    d = donemler(y - st)
    return dict(fark=d, aralik=list(aralik((y - st).to_numpy())), sonuc="KATIYOR" if all(v >= KATKI for v in d) else "KATMIYOR")


def dilim_(i: int):
    """Aylık puan sırasının i. beşte biri (0 en düşük)."""
    def sec_(g: pd.DataFrame) -> pd.Series:
        q = g["puan"].rank(pct=True, method="first")
        return g[(q > i / 5) & (q <= (i + 1) / 5)]["s"]
    return sec_


def olc() -> dict:
    k = pd.read_parquet(KLASOR / "karne.parquet")
    F = Fiyatlar(sorted(k["s"].unique()))
    ay = sorted(k["t"].unique())
    grup = {t: g for t, g in k.groupby("t")}
    bas = {t: int(F.ix.get_loc(t)) + 1 for t in ay}
    kur = lambda sec_: F.aylik([F.dilim(t, [(s, bas[t]) for s in sec_(grup[t])]) for t in ay])
    al = k[k["baslik"] == UCUZ_IYI]
    with ProcessPoolExecutor(12) as ex:
        tk = {(s, t): (ana, gir) for l in ex.map(teknik_is, [(s, sorted(g["t"])) for s, g in al.groupby("s")], chunksize=2) for s, t, ana, gir in l}
    ev, st = kur(lambda g: g["s"]), kur(lambda g: g[g["baslik"] == UCUZ_IYI]["s"])
    spy = ((1 + pd.Series(F.spy_r, index=F.ix)).groupby(F.ix.to_period("M")).prod() - 1).reindex(st.index)
    ilk = F.ix[bas[ay[0]] - 1].to_period("M")
    ev, st, spy = (q[q.index > ilk] for q in (ev, st, spy))
    sec_ = {t: list(g["s"]) for t, g in al.groupby("t")}
    a19 = F.aylik([F.dilim(t, [(s, bas[t]) for s in sec_.get(t, []) if tk[s, t][0] >= 0]) for t in ay]).reindex(st.index)
    sira = lambda g: None if g is None else int(F.ix.get_loc(pd.Timestamp(g)))
    b19 = F.aylik([F.dilim(t, [(s, sira(tk[s, t][1])) for s in sec_.get(t, [])]) for t in ay]).reindex(st.index)
    ort = float(pd.Series([len(sec_.get(t, [])) for t in ay]).median())
    # bekleyen daha ucuza mı aldı: aynı hissenin iki giriş açılışı
    fy = []
    for (s, t), (_, g) in tk.items():
        if g is not None:
            x = fiyat_oku(s)
            o = x["Open"] * x["Adj Close"] / x["Close"]
            i = F.ix[bas[t]]
            if i in o.index:
                fy.append(float(o[pd.Timestamp(g)] / o[i] - 1))
    tarif = {ad: donemler(kur(s).reindex(st.index) - ev) for ad, s in (("yalnız iyi", lambda g: g[g["iyi"]]["s"]), ("yalnız ucuz", lambda g: g[g["ucuz"]]["s"]), ("F-Skoru ≥ 7", lambda g: g[g["f"] >= 7]["s"]), *((f"puan dilimi {i + 1}", dilim_(i)) for i in range(5)))}
    out = dict(tarih=f"{F.ix[-1]:%Y-%m-%d}", ay=len(st), secim=len(al), hisse=int(al["s"].nunique()), evren_hisse=int(k["s"].nunique()), donem=[d[0] for d in DONEM], t18=t18(st, ev, spy, ort), t19a=t19(a19, st), t19b=t19(b19, st), tarif=tarif,
               aylik=dict(strateji=donemler(st), evren=donemler(ev), spy=donemler(spy)), yillik={ad: float((1 + r).prod() ** (12 / len(r)) - 1) for ad, r in (("strateji", st), ("evren", ev), ("spy", spy), ("egilim", a19), ("bekle", b19))},
               bekle=dict(calisti=float(np.mean([g is not None for _, g in tk.values()])), giris_farki=float(np.mean(fy)), ucuza=float(np.mean(np.array(fy) < 0))), asagi=float(np.mean([a < 0 for a, _ in tk.values()])))
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.DataFrame(dict(strateji=st, evren=ev, spy=spy, egilim=a19, bekle=b19)).to_csv(KLASOR / "aylik.csv")
    return out


def rapor(j: dict) -> str:
    p = lambda v: f"{100 * v:+.2f}".replace(".", ",").replace("-", "−")
    yz = lambda v, n=1: f"%{100 * v:.{n}f}".replace(".", ",").replace("-", "−")
    a, b, c, m = j["t18"], j["t19a"], j["t19b"], j["aylik"]
    s = ["# Rapor 51: İyi şirketi ucuzken almak endeksi geçti mi, teknik alım yeri buna bir şey kattı mı? (ABD)", "",
         f"Veri sonu: {j['tarih']} · betik `python -m olcum.birlesik_testi olc` · ön kayıt `a556a56` (PLAN.md 60). Yatırım tavsiyesi değildir.", "",
         "**Hayır.** Panelin \"İyi şirket, fiyatı benzerlerinden ucuz\" dediği hisseler ilk iki dönemde hem benzerlerinin ortalamasının hem S&P 500'ün gerisinde kaldı; yalnız 2022–2026'da öndeydi. Teknik süzgeç ve teknik alım yerini beklemek de her dönemde işe yarayan bir katkı vermedi.", "",
         f"Her ay sonu, o gün piyasa değeri en büyük 300 ABD şirketi (toplam {j['evren_hisse']} ayrı şirket, {j['ay']} ay). Yalnız o güne kadar SEC'e verilmiş bildirimler. Ertesi açılışta alınır, 6 ay tutulur; masraf ve temettü dâhil.", "",
         f"## T18: iyi + ucuz — **{a['sonuc']}**", "", "| Dönem | Seçilenler (aylık) | 300 şirketin ortalaması | S&P 500 | Ortalamaya göre | S&P 500'e göre |", "|---|---|---|---|---|---|"]
    s += [f"| {d} | %{p(m['strateji'][i])} | %{p(m['evren'][i])} | %{p(m['spy'][i])} | **{p(a['evrene_gore'][i])} puan** | {p(a['spye_gore'][i])} puan |" for i, d in enumerate(j["donem"])]
    s += ["", f"- Ortalamaya göre aylık farkın %90 aralığı {p(a['aralik'][0])} … {p(a['aralik'][1])} puan: sıfırı içeriyor, yani şanstan ayırt edilemiyor.", f"- Yıllık getiri: seçilenler {yz(j['yillik']['strateji'])}, 300 şirketin ortalaması {yz(j['yillik']['evren'])}, S&P 500 {yz(j['yillik']['spy'])}.",
          f"- En büyük düşüş (ay sonlarıyla): seçilenler {yz(a['dusus'])}, S&P 500 {yz(a['dusus_spy'])}. Bir ayda ortanca {a['ortanca_hisse']:.0f} hisse seçildi.", "",
          "## T19: teknik bir şey katıyor mu?", "", "T18'e göre aylık fark, puan. Şart: üç dönemde de en az +0,10.", "", "| | " + " | ".join(j["donem"]) + " | Sonuç |", "|---|---|---|---|---|",
          f"| a) Ana yönü aşağı olanı alma | {' | '.join(p(v) for v in b['fark'])} | **{b['sonuc']}** |", f"| b) Teknik alım yerini bekle (en çok 63 gün) | {' | '.join(p(v) for v in c['fark'])} | **{c['sonuc']}** |", "",
          f"- Alım kuralı seçimlerin yalnız {yz(j['bekle']['calisti'], 0)} kadarında çalıştı. Öteki {yz(1 - j['bekle']['calisti'], 0)} hiç alınmadı, para S&P 500'de kaldı; b satırındaki ilk iki artı büyük olasılıkla bundandır (o yıllarda S&P 500 seçilenlerden iyiydi).",
          f"- **Beklemek daha ucuza aldırmadı:** kural çalıştığında giriş fiyatı, hemen almaya göre ortalama {yz(j['bekle']['giris_farki'])} daha yüksekti; yalnız {yz(j['bekle']['ucuza'], 0)} kadarında daha ucuza alındı.", f"- Seçilenlerin {yz(j['asagi'], 0)} kadarında ana yön zaten aşağıydı: ucuz hisse çoğu kez düşmüş hissedir.", "",
          "## Tarif: neyin payı var? (şarta girmez, kurala çevrilmez)", "", "300 şirketin ortalamasına göre aylık fark, puan.", "", "| Seçim | " + " | ".join(j["donem"]) + " |", "|---|---|---|---|"]
    s += [f"| {k}{' (en düşük)' if k.endswith('1') else ' (en yüksek)' if k.endswith('5') else ''} | {' | '.join(p(v) for v in d)} |" for k, d in j["tarif"].items()]
    s += ["", "Yüksek puan 2017'den sonra biraz önde, 2012–2016'da geride. Bu tabloya bakıp yeni kural yazılmaz; o ancak yeni ön kayıtla ve ileriye dönük kayıtla sınanır.", "",
          "## Sınırlar", "", "- **Önyargı (hayatta kalma):** batan ve satılan şirketlerin fiyatı yok. Bu ucuz hisseyi olduğundan iyi gösterir; buna rağmen geçmedi.", "- Panelde Yahoo'nun tamamladığı satırlar (bazı borç, nakit, brüt kâr) geçmişte boş kaldı; F-Skoru 2012'de şirketlerin yaklaşık dörtte birinde hesaplanamadı.",
          "- Sektör ve şirket türü bugünküdür. Altı aydan eski bilançosu olan şirket o ay ölçülmedi (200 gün; ön kayıtta yazmıyordu).", "- Para SPY'de beklerken masraf yazılmadı: bekleyen kolu biraz kayırır.", "- Sonuç yalnız büyük ABD şirketleri içindir. **BIST'te sınanmadı:** bunun için her bilançonun açıklandığı gün gerekir; elimizde yalnız az sayıda hisse için var (RAPOR_39).", "- Kontrol: portföy kodu kullanılmadan yapılan ayrı hesap aynı işareti ve yakın büyüklüğü verdi (−0,09 / −0,14 / +0,39 puan).", ""]
    return "\n".join(s)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "hazirla":
        hazirla()
    elif sys.argv[1] == "rapor":                                                 # yeniden ölçmeden, kayıtlı sonuçtan
        RAPOR.write_text(rapor(json.loads(CIKTI.read_text(encoding="utf-8"))), encoding="utf-8")
    else:
        j_ = olc()
        RAPOR.write_text(rapor(j_), encoding="utf-8")
        print(json.dumps(j_, ensure_ascii=False, indent=1))
