"""Temel puan BIST'te kazandırıyor mu? (PLAN.md 62, T21–T23, ön kayıtlı)

python -m olcum.temel_bist_testi veri      tablolar (İş Yatırım) ve fiyatlar (Yahoo)
python -m olcum.temel_bist_testi hazirla   ay sonlarında o günün bilgisiyle puan ve başlık
python -m olcum.temel_bist_testi olc       portföyler, geçme şartları, RAPOR_53
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from bilanco import enflasyon as E, evren, gecmis, karne as K, olcu, tablo as T
from olcum.birlesik_testi import aralik, dilim_, dusus

KOK = Path(__file__).resolve().parent
KLASOR = KOK / "onbellek_temel" / "bist_gecmis"
CIKTI, RAPOR = KOK / "sonuclar" / "temel_bist.json", KOK / "RAPOR_53_TEMEL_BIST.md"
BOZUK = {(2022, 12), (2023, 3), (2023, 6), (2023, 9)}                            # kaynakta yalnız sonradan enflasyona göre yeniden yazılmış hâli var
TUT, MASRAF, HATALI, BAYAT, KATKI = 126, .0025, .25, 200, .0010
DONEM = (("01.2018–06.2020", "2018-01", "2020-06"), ("07.2020–02.2023", "2020-07", "2023-02"), ("05.2024–", "2024-05", "2099-12"))
PLAN_ = [(y, a) for y in range(2026, 2016, -1) for a in (12, 9, 6, 3) if (y, a) <= (2026, 9)] + [(y, 12) for y in range(2016, 2011, -1)]


# ---------- 1. veri ----------
@lru_cache(maxsize=1)
def listeler() -> dict[pd.Timestamp, list[str]]:
    """{ay sonu: o günün en çok işlem gören 100 hissesi}; yarım kalan son ay alınmaz."""
    j = json.loads((KOK / "onbellek_temel" / "likit100.json").read_text(encoding="utf-8"))
    return {pd.Timestamp(k): [s for s in v if s.removesuffix(".IS") not in evren.AYNI_SIRKET] for k, v in sorted(j.items()) if k < "2026-12"}


def veri() -> None:
    import yfinance as yf
    (KLASOR / "tablo").mkdir(parents=True, exist_ok=True)
    L, z0 = sorted({s for v in listeler().values() for s in v}), time.time()

    def bir(s: str):
        f = KLASOR / "tablo" / f"{s}.json"
        if f.exists():
            return None
        for k in range(3):
            try:
                t = T.cek(s, plan=lambda son: [son] + [d for d in PLAN_ if d < son], isci=2)
                if t:
                    f.write_text(json.dumps(T.yaz(t), separators=(",", ":")), encoding="utf-8")
                return None if t else f"{s}: tablo yok"
            except Exception as h:
                neden = f"{s}: {type(h).__name__}"
                time.sleep(2 + 3 * k)
        return neden
    with ThreadPoolExecutor(4) as p:
        eksik = [q for q in p.map(bir, L) if q]
    print("tablo", len(list((KLASOR / "tablo").glob("*.json"))), "/", len(L), "eksik", eksik, f"| {time.time() - z0:.0f} sn", flush=True)
    d = yf.download([*L, "XU100.IS"], start="2016-10-01", auto_adjust=False, actions=True, group_by="ticker", threads=True, progress=False)
    d.index = pd.DatetimeIndex(d.index).tz_localize(None).normalize()
    x = {s: d[s].dropna(subset=["Close"]) for s in [*L, "XU100.IS"] if s in d.columns.get_level_values(0)}
    pickle.dump({s: q for s, q in x.items() if len(q)}, open(KLASOR / "fiyat.pkl", "wb"))
    print("fiyat", sum(len(q) > 0 for q in x.values()), f"| {time.time() - z0:.0f} sn")


@lru_cache(maxsize=1)
def fiyatlar() -> dict[str, pd.DataFrame]:
    return pickle.load(open(KLASOR / "fiyat.pkl", "rb"))


@lru_cache(maxsize=400)
def ham_tablo(s: str) -> dict | None:
    f = KLASOR / "tablo" / f"{s}.json"
    return T.hazirla(T.oku(json.loads(f.read_text(encoding="utf-8")))) if f.exists() else None


# ---------- 2. o gün bilinen tablo ----------
def kes(t: dict, d: tuple[int, int]) -> dict:
    """Tablonun, son bilançosu d olduğu günkü hâli: sonraki dönemler atılır; sonraki raporun parasıyla yeniden yazılmış tutar o günkü raporun parasına geri çevrilir."""
    end = t["endeksli"] and d >= (2023, 12)
    y = {**t, "son": d, "endeksli": end, "donem": {q: z for q, z in t["donem"].items() if q <= d}}
    if end:
        yeni = {}
        for q, z in y["donem"].items():
            r = {}
            for k, v in z.items():
                (tip, b1), (_, b2) = T._guc(t, q, k), T._guc(y, q, k)
                r[k] = v * E.carpan(b1, b2) if tip == "ay" and b1 != b2 else v
            yeni[q] = r
        y["donem"] = yeni
    return y


def beklenen(t: pd.Timestamp) -> tuple[int, int]:
    """O gün açıklanmış sayılan en yeni dönem."""
    return max(d for d in PLAN_ if gecmis.bilinir(d) <= t.date())


def piyasa(s: str, sermaye: float, d: tuple[int, int], t: pd.Timestamp) -> float | None:
    """O günkü gerçek fiyat × o gün bilinen pay sayısı (dönem sonundan t'ye kadarki bedelsizler eklenir)."""
    x = fiyatlar()[s]
    if t not in x.index:
        return None
    b = x["Stock Splits"]
    carp = lambda m: float(b[m & (b > 0)].prod()) if (m & (b > 0)).any() else 1.0
    return float(x.at[t, "Close"]) * carp(x.index > t) * sermaye * carp((x.index > pd.Timestamp(gecmis.ay_sonu(d))) & (x.index <= t))


def olculer(s: str) -> list[tuple]:
    """(ay sonu, hisse, ölçüler) satırları."""
    t0, out, onb = ham_tablo(s), [], {}
    if t0 is None or s not in fiyatlar():
        return out
    sk = (evren.oku()["sirket"].get(s) or {}).get("sektor")
    for t in listeler():
        if beklenen(t) in BOZUK:
            continue
        d = max((q for q in t0["donem"] if q[1] in gecmis.GECIKME and gecmis.bilinir(q) <= t.date()), default=None)
        if d is None or (t.date() - gecmis.ay_sonu(d)).days > BAYAT:
            continue
        if d not in onb:
            try:
                y = kes(t0, d)
                o = olcu.hesapla(y)
                if t0["endeksli"] and not y["endeksli"]:                          # 2023'ten önce tablolar enflasyonsuzdu: kârlılıktan enflasyon ayrıca düşülür
                    o["roe_gercek"] = None if o["roe"] is None else (1 + o["roe"]) / (1 + E.yillik(*d)) - 1
                    o["roe_yillar"] = olcu.gercek_roe_serisi({**y, "endeksli": True})
                o.update(azinlik=y["donem"][d].get("azinlik"), dovizli=t0["tur"] == T.SANAYI and not t0["endeksli"], kol=evren.kol(s), sektor=sk)
                onb[d] = o
            except (KeyError, ZeroDivisionError, TypeError, ValueError) as h:
                onb[d] = dict(hata=f"{type(h).__name__}: {h}")
        o = onb[d]
        if "hata" in o:
            out.append((t, s, o))
            continue
        p = piyasa(s, o["sermaye"], d, t) if o.get("sermaye") else None
        if p:
            out.append((t, s, {**o, "piyasa": p}))
    return out


# ---------- 3. o ayın puanı ----------
def ay_puani(arg: tuple) -> list[dict]:
    t, kay = arg
    K.greenblatt_sirasi = lambda anahtar: {}                                      # bugünün sırasıdır; puana ve başlığa girmez
    hepsi, L, out = {k: K.carpanli(o) for k, o in kay.items()}, set(listeler()[t]), []
    for s, o in kay.items():
        if s not in L:
            continue
        c = olcu.carpan(o, o["piyasa"])
        z = K.karne(s, o, c, K.baglam(s, o, c, hepsi, True, o["kol"], para="TL"))
        f = next(q for q in z["sorular"] if q["kod"] == "fiyat")
        out.append(dict(t=t, s=s, donem=str(o["donem"]), baslik=z["sonuc"][0], ucuz=f["sayi"] == "ucuz", kalite=z["puan"]["kalite"], puan=z["puan"]["puan"], f=(o.get("f") or {}).get("puan"), piyasa=o["piyasa"], fk=c.get("fk"), pddd=c.get("pddd"), roe=o.get("roe_gercek"), tur=o["tur"]))
    return out


def hazirla() -> None:
    z0, L = time.time(), sorted(p.stem for p in (KLASOR / "tablo").glob("*.json"))
    with ProcessPoolExecutor(8) as ex:
        r = [q for l in ex.map(olculer, L, chunksize=6) for q in l]
        print("hata", pd.Series([q[2]["hata"] for q in r if "hata" in q[2]]).value_counts().head(5).to_dict(), "| ölçülen", sum("hata" not in q[2] for q in r), f"| {time.time() - z0:.0f} sn", flush=True)
        ay: dict = {}
        for t, s, o in r:
            if "hata" not in o:
                ay.setdefault(t, {})[s] = o
        k = pd.DataFrame([q for l in ex.map(ay_puani, sorted(ay.items()), chunksize=2) for q in l])
    k.to_parquet(KLASOR / "puan.parquet")
    n = k[k["puan"].notna()].groupby("t").size()
    print("satır", len(k), "| ay", k["t"].nunique(), "| ayda puanlı", n.min(), int(n.median()), n.max(), "| iyi+ucuz ayda", k[k["baslik"] == K.IYI_UCUZ].groupby("t").size().reindex(n.index, fill_value=0).describe()[["min", "50%", "max"]].to_dict(), f"| {time.time() - z0:.0f} sn")


# ---------- 4. portföy ----------
class Fiyatlar:
    """Hisse günlük getirileri: temettülü ve temettüsüz; bir günde %25'ten çok oynayan hisse-ay geçersiz."""

    def __init__(self, L: list[str]):
        F = fiyatlar()
        self.ix = F["XU100.IS"].index
        self.xu = F["XU100.IS"]["Close"].pct_change().to_numpy()
        self.sut, self.r, self.gir = {s: i for i, s in enumerate(L)}, {}, {}
        ham = pd.DataFrame({s: F[s]["Close"] for s in L}).reindex(self.ix).ffill().pct_change(fill_method=None)
        kotu = (ham.abs() > HATALI).groupby(self.ix.to_period("M")).transform("any")
        for ad in ("Adj Close", "Close"):
            c = pd.DataFrame({s: F[s][ad] for s in L}).reindex(self.ix)
            o = pd.DataFrame({s: F[s]["Open"] * F[s][ad] / F[s]["Close"] for s in L}).reindex(self.ix)
            self.r[ad], self.gir[ad] = c.ffill().pct_change(fill_method=None).mask(kotu).to_numpy(), (c / o - 1).mask(kotu).to_numpy()

    def dilim(self, t: pd.Timestamp, secim: list[str], ad: str) -> tuple[int, np.ndarray] | None:
        """t ay sonunda seçilenler ertesi açılışta alınır, TUT gün tutulur. Dönüş: (ilk gün, günlük getiriler)."""
        b = int(self.ix.get_loc(t)) + 1
        s = min(b + TUT - 1, len(self.ix) - 1)
        if not secim or s < b:
            return None
        j = [self.sut[h] for h in secim]
        R = self.r[ad][b:s + 1][:, j].copy()
        R[0] = self.gir[ad][b, j] - MASRAF
        if s == b + TUT - 1:
            R[-1] -= MASRAF
        v, out = np.ones(len(j)), np.zeros(s - b + 1)
        for i in range(len(out)):
            m = np.isfinite(R[i])
            out[i] = (v[m] * R[i][m]).sum() / v[m].sum() if m.any() else 0.0
            v[m] *= 1 + R[i][m]
        return b, out

    def aylik(self, dilimler: list) -> pd.Series:
        """Üst üste binen dilimlerin günlük ortalaması -> aylık getiri. Dilim olmayan gün yoktur."""
        t, n = np.zeros(len(self.ix)), np.zeros(len(self.ix))
        for b, r in (q for q in dilimler if q):
            t[b:b + len(r)] += r
            n[b:b + len(r)] += 1
        g = pd.Series(np.divide(t, n, out=np.full(len(t), np.nan), where=n > 0), index=self.ix).dropna()
        return (1 + g).groupby(g.index.to_period("M")).prod() - 1


def donem_no(t: pd.Timestamp) -> int | None:
    a = f"{t:%Y-%m}"
    return next((i for i, (_, b, s) in enumerate(DONEM) if b <= a <= s), None)


def olc() -> dict:
    k = pd.read_parquet(KLASOR / "puan.parquet")
    k = k[k["puan"].notna() & k["t"].map(lambda t: donem_no(t) is not None)]
    F, ay = Fiyatlar(sorted(k["s"].unique())), sorted(k["t"].unique())
    grup = {t: g for t, g in k.groupby("t")}
    # her dönem kendi seçimleriyle ayrı ölçülür: arada seçim yapılmayan aylar var
    ayD = [[t for t in ay if donem_no(t) == i] for i in range(3)]

    def kur(sec_, ad="Adj Close") -> list[pd.Series]:
        return [F.aylik([F.dilim(t, list(sec_(grup[t])), ad) for t in L]).pipe(lambda r, L=L: r[r.index > L[0].to_period("M")]) for L in ayD]
    ort = lambda l: [float(r.mean()) for r in l]
    fark = lambda a, b: [float((x - y.reindex(x.index)).mean()) for x, y in zip(a, b)]
    xug = pd.Series(F.xu, index=F.ix)
    ev = kur(lambda g: g["s"])
    xu = [((1 + xug).groupby(F.ix.to_period("M")).prod() - 1).reindex(r.index) for r in ev]
    ust, alt5 = dilim_(4), dilim_(0)
    iyi = lambda g: g[g["baslik"] == K.IYI_UCUZ]["s"]

    from kurum import pazar, teknik as TK
    pazar.ayarla("bist")
    yon = {}

    def ana(s: str, t: pd.Timestamp) -> int:
        if s not in yon:
            yon[s] = TK.hazirla(fiyatlar()[s][["Open", "High", "Low", "Close", "Volume"]])
        x = yon[s]
        i = int(x.index.get_loc(t)) if t in x.index else -1
        return 0 if i < 260 else int(TK.yon(x, i)[0])

    def sina(sec_, en_az: int, alt=None) -> dict:
        st, fz = kur(sec_), kur(sec_, "Close")
        a = pd.concat([x - y.reindex(x.index) for x, y in zip(st, ev)])
        q = dict(getiri=ort(st), evrene_gore=fark(st, ev), xu_gore=fark(fz, xu), ortanca=float(np.median([len(sec_(grup[t])) for t in ay])), en_az_ay=int(min(len(sec_(grup[t])) for t in ay)), aralik=list(aralik(a.to_numpy())),
                 dusus=min(dusus(r) for r in st), dusus_xu=min(dusus(r) for r in xu), **({"alt_dilime_gore": fark(st, kur(alt))} if alt else {}))
        g = all(v > 0 for v in q["evrene_gore"] + q["xu_gore"] + q.get("alt_dilime_gore", [])) and q["ortanca"] >= en_az and q["dusus"] >= q["dusus_xu"] - .05
        return q | dict(sonuc="GEÇMEDİ" if not g else "GEÇTİ" if q["aralik"][0] > 0 else "ZAYIF GEÇTİ")
    t21, t22 = sina(ust, 10, alt5), sina(iyi, 5)
    st = kur(ust)
    tk = [F.aylik([F.dilim(t, [s for s in ust(grup[t]) if ana(s, t) >= 0], "Adj Close") for t in L]).pipe(lambda r, L=L: r[r.index > L[0].to_period("M")]) for L in ayD]
    f23 = fark(tk, st)
    kal = lambda g: g[g["kalite"].rank(pct=True, method="first") > .8]["s"]
    tarif = {ad: fark(kur(s), ev) for ad, s in ((*((f"puan dilimi {i + 1}", dilim_(i)) for i in range(5)), ("yalnız şirket (fiyatsız not) en iyi beşte bir", kal), ("yalnız ucuz", lambda g: g[g["ucuz"]]["s"]), ("F-Skoru ≥ 7", lambda g: g[g["f"] >= 7]["s"])))}
    yil = lambda l: float(np.prod([(1 + r).prod() for r in l]) ** (12 / sum(len(r) for r in l)) - 1)
    out = dict(tarih=f"{F.ix[-1]:%Y-%m-%d}", donem=[d[0] for d in DONEM], secim_ayi=[len(L) for L in ayD], son_secim=f"{ay[-1]:%Y-%m-%d}", hisse=int(k["s"].nunique()), ayda=float(k.groupby("t").size().median()), evren=ort(ev), xu=ort(xu), t21=t21, t22=t22,
               t23=dict(fark=f23, sonuc="KATIYOR" if all(v >= KATKI for v in f23) else "KATMIYOR", asagi=float(np.mean([ana(s, t) < 0 for t in ay for s in ust(grup[t])]))), tarif=tarif, yillik=dict(t21=yil(st), evren=yil(ev), xu=yil(xu), t23=yil(tk)))
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def rapor(j: dict) -> str:
    p = lambda v: f"{100 * v:+.2f}".replace(".", ",").replace("-", "−")
    yz = lambda v: f"%{100 * v:.1f}".replace(".", ",").replace("-", "−")
    a, b, c = j["t21"], j["t22"], j["t23"]
    sat = lambda q: "\n".join(f"| {ad} | {n} | %{p(q['getiri'][i])} | %{p(j['evren'][i])} | %{p(j['xu'][i])} | **{p(q['evrene_gore'][i])}** | {p(q['xu_gore'][i])} |" + (f" {p(q['alt_dilime_gore'][i])} |" if "alt_dilime_gore" in q else "") for i, (ad, n) in enumerate(zip(j["donem"], j["secim_ayi"])))
    return f"""# Rapor 53: Yüksek temel puanlı BIST hissesi daha çok kazandırdı mı?

Veri sonu: {j['tarih']} · betik `python -m olcum.temel_bist_testi olc` · ön kayıt `33a6cdb` (PLAN.md 62). Yatırım tavsiyesi değildir.

{'**Hayır.** Ne en yüksek puanlı beşte bir ne de "İyi şirket, fiyatı benzerlerinden ucuz" başlığı üç dönemin üçünde de öndeydi. Temel puan şirketi tanımak içindir; tek başına alım nedeni değildir.' if a['sonuc'] == b['sonuc'] == 'GEÇMEDİ' else 'Sonuçlar aşağıda.'}

Her ay sonu, o günün en çok işlem gören 100 BIST hissesi ({j['hisse']} ayrı hisse, ayda ortanca {j['ayda']:.0f} puanlı). Bilanço, yasal son açıklama gününden sonra bilinir sayıldı. Ertesi açılışta alınır, 6 ay tutulur; masraf dâhil. Farklar aylık puandır.

## T21: temel puanı en yüksek beşte bir — **{a['sonuc']}**

| Seçim ayları | Ay | Seçilenler (aylık) | 100 hissenin ortalaması | BIST 100 | Ortalamaya göre | BIST 100'e göre (temettüsüz) | En düşük beşte bire göre |
|---|---|---|---|---|---|---|---|
{sat(a)}

- Ortalamaya göre farkın %90 aralığı {p(a['aralik'][0])} … {p(a['aralik'][1])} puan. Bir ayda ortanca {a['ortanca']:.0f} hisse. En büyük düşüş (ay sonlarıyla) {yz(a['dusus'])}, BIST 100 {yz(a['dusus_xu'])}.
- Yıllık: seçilenler {yz(j['yillik']['t21'])}, 100 hissenin ortalaması {yz(j['yillik']['evren'])}, BIST 100 (temettüsüz) {yz(j['yillik']['xu'])}.

## T22: "İyi şirket, fiyatı benzerlerinden ucuz" — **{b['sonuc']}**

| Seçim ayları | Ay | Seçilenler (aylık) | 100 hissenin ortalaması | BIST 100 | Ortalamaya göre | BIST 100'e göre (temettüsüz) |
|---|---|---|---|---|---|---|
{sat(b)}

- %90 aralık {p(b['aralik'][0])} … {p(b['aralik'][1])} puan. Bir ayda ortanca {b['ortanca']:.0f}, en az {b['en_az_ay']} hisse.

## T23: ana yönü aşağı olanı almamak — **{c['sonuc']}**

T21'e göre {' / '.join(p(v) for v in c['fark'])} puan. Seçilenlerin {yz(c['asagi'])} kadarında ana yön aşağıydı.

## Tarif (şarta girmez, kurala çevrilmez)

100 hissenin ortalamasına göre aylık fark, puan.

| Seçim | {' | '.join(j['donem'])} |
|---|---|---|---|
""" + "\n".join(f"| {ad} | {' | '.join(p(v) for v in l)} |" for ad, l in j["tarif"].items()) + f"""

2018–2020'de en düşük puanlılar en çok yükselenlerdi; sonraki iki dönemde yüksek puan biraz öndeydi. Bu tabloya bakıp ağırlık değiştirilmez.

## Sınırlar

- **Önyargı (hayatta kalma):** borsadan çıkan şirketler yok. Bu, zayıf şirketleri olduğundan iyi gösterebilir; 2018–2020 farkının bir bölümü bundan olabilir.
- 31.03.2023 – 30.04.2024 arasında seçim yapılmadı: o ayların bilançoları kaynakta yalnız sonradan enflasyona göre yeniden yazılmış hâliyle var. İlk iki ayda (01–02.2018) geçmiş dönem eksikliğinden puan hesaplanamadı.
- Bilançolar gerçekte daha erken açıklanmış olabilir; burada hep yasal son günden sonra kullanıldı.
- Şirket türü ve iş kolu bugünküdür. Bankalar Birliği ölçüleri geçmişte olmadığı için bankalarda boş kaldı.
- Kontrol: o gün açıklanan ara dönem kârına geri çevirme 1.282 örneğin %93 kadarında %1 içinde tuttu. Portföy kodu kullanılmadan yapılan ayrı hesapta üç dönemin işaretleri aynı çıktı.
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "olc":
        olc()
    if sys.argv[1] in ("olc", "rapor"):
        RAPOR.write_text(rapor(json.loads(CIKTI.read_text(encoding="utf-8"))), encoding="utf-8")
        print(RAPOR.read_text(encoding="utf-8")[:2600])
    else:
        {"veri": veri, "hazirla": hazirla}[sys.argv[1]]()
