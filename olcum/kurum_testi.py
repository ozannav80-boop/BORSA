"""KURUM motorunun ölçümü -> RAPOR_39_KURUM.md. Kurallar ve geçme şartları PLAN.md madde 47'de, ölçümden önce yazıldı (e6ff790).

python -m olcum.kurum_testi --kazanc   bilanço takvimini ve temettü düzeltmesiz kapanışları toplar
python -m olcum.kurum_testi            ölçer, sonucu olcum/sonuclar/kurum.json'a yazar
"""
import json
import sys
import warnings
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
from kurum import karar as KR
from kurum import piyasa as PI
from kurum import teknik as T
from olcum.altyapi import supheli_gunler, tarih_bootstrap
from olcum.evren import OLCUM_BAS, donem
from olcum.genis_evren import ozellik_hafif
from olcum.maliyet import KOMISYON, alis_fiyati, net_getiri, satis_fiyati
from olcum.veri_duzelt import bolunmeler, ham_oku, temiz_veri

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
TEMEL = KOK / "onbellek_temel"
SONUC = KOK / "sonuclar" / "kurum.json"
DN = ("gelistirme", "dogrulama", "son_sinav")
SURE, KONTROL_N = 20, 10


# ------------------------------------------------------------------ veri
def likit():
    return {pd.Timestamp(k): v for k, v in json.loads((TEMEL / "likit100.json").read_text()).items()}


def kazanc_oku():
    k = pd.read_parquet(TEMEL / "kazanc.parquet")
    k = k[k["gercek"].notna()].copy()
    tr = k["zaman"].dt.tz_convert("Europe/Istanbul")
    # 18:00'den sonra açıklanan bilanço o günün kapanışında bilinmez
    k["gun"] = (tr.dt.tz_localize(None) + pd.to_timedelta(np.where(tr.dt.hour >= 18, 1, 0), unit="D")).dt.normalize()
    k = k.sort_values(["sembol", "gun"]).drop_duplicates(["sembol", "gun"], keep="last")
    return k[["sembol", "gun", "tahmin", "gercek", "surpriz"]].reset_index(drop=True)


def ham_kapanis_topla(semboller):
    import yfinance as yf
    d = yf.download(semboller, start="2017-01-01", auto_adjust=False, progress=False, threads=True)["Close"]
    d.index = pd.DatetimeIndex(d.index).tz_localize(None).normalize()
    d.to_parquet(TEMEL / "ham_kapanis.parquet")
    return d


def sutunlar(k, ham, a, semboller):
    """a ay sonunda, yalnız o güne kadar AÇIKLANMIŞ bilançolarla kazanç ve değer sütunları (0-100 yüzdelik)."""
    out = {}
    for s in semboller:
        z = k[(k["sembol"] == s) & (k["gun"] <= a)]
        if not len(z):
            continue
        son = z.iloc[-1]
        r = {}
        if (a - son["gun"]).days <= 100:
            if np.isfinite(son["surpriz"]):
                r["surpriz"] = float(np.clip(son["surpriz"], -100, 100))
            e = z[(z["gun"] >= son["gun"] - pd.Timedelta(days=400)) & (z["gun"] <= son["gun"] - pd.Timedelta(days=330))]
            if len(e):
                y, x = son["gercek"], e.iloc[-1]["gercek"]
                r["buyume"] = float((y - x) / (abs(y) + abs(x))) if abs(y) + abs(x) > 0 else np.nan
        d4 = z[z["gun"] > a - pd.Timedelta(days=380)].tail(4)
        if len(d4) == 4 and s in ham:
            f = ham[s].loc[:a].dropna()
            if len(f):
                r["fk_ters"] = float(d4["gercek"].sum() / f.iloc[-1])
        if r:
            out[s] = r
    t = pd.DataFrame(out).T.reindex(columns=["surpriz", "buyume", "fk_ters"]).astype(float)
    y = t.rank(pct=True) * 100
    return pd.DataFrame({"kazanc": y[["surpriz", "buyume"]].mean(axis=1), "deger": y["fk_ters"]})


class Veri:
    def __init__(self):
        self.ev = likit()
        hep = sorted(set().union(*self.ev.values()))
        sp = bolunmeler(hep)
        self.d, self.k = {}, {}
        for s in hep:
            r = temiz_veri(s, sp)
            if r is not None and len(r[0]) > 300:
                self.d[s], self.k[s] = r[0], r[1]
        self.xu = ham_oku("XU100.IS")
        self.sup = {s: pd.Series(supheli_gunler(x, s), index=x.index) for s, x in self.d.items()}
        self.kz = kazanc_oku()
        f = TEMEL / "ham_kapanis.parquet"
        self.ham = pd.read_parquet(f) if f.exists() else ham_kapanis_topla(sorted(self.kz["sembol"].unique()))

    def puanlar(self):
        """{ay sonu: DataFrame(guc, kazanc, deger)}; güç o ayın likit-100'ü içinde yüzdelik."""
        oz = {s: ozellik_hafif(x, self.xu) for s, x in self.d.items()}
        out = {}
        for a, ev in self.ev.items():
            t = S.puan_tablosu(S.gun_tablosu({s: oz[s] for s in ev if s in oz}, a)).dropna(subset=["puan"])
            g = (t["puan"].rank(pct=True) * 100).rename("guc")
            out[a] = pd.concat([g, sutunlar(self.kz, self.ham, a, list(g.index))], axis=1).reindex(g.index)
        return out


def xu_getiri(xu, g, c):
    return float(xu["Close"].asof(c) / xu["Open"].asof(g) - 1)


def ozet(v, t, kume="W"):
    v, t = pd.Series(v, dtype=float), pd.DatetimeIndex(t)
    b = tarih_bootstrap(v.to_numpy(), t, kume=kume)
    return dict(n=int(v.notna().sum()), ort=b["ort"], alt=b["alt"], ust=b["ust"])


# ------------------------------------------------------------------ T1
def t1(V):
    sat = []
    for s, z in V.kz.groupby("sembol"):
        if s not in V.d:
            continue
        x, car = V.d[s], V.k[s]
        for _, e in z.iterrows():
            if not np.isfinite(e["surpriz"]):
                continue
            t = x.index.searchsorted(e["gun"])
            if t < 1 or t >= len(x) or (x.index[t] - e["gun"]).days > 5 or x.index[t] < OLCUM_BAS:
                continue
            tepki = x["Close"].iat[t] / x["Close"].iat[t - 1] - 1 - (V.xu["Close"].asof(x.index[t]) / V.xu["Close"].asof(x.index[t - 1]) - 1)
            r = dict(sembol=s, tarih=x.index[t], surpriz=e["surpriz"], tepki=tepki, donem=donem(x.index[t]))
            for h in (20, 60):
                if t + h < len(x) and not V.sup[s].iloc[t + 1:t + h + 1].any():
                    r[f"f{h}"] = net_getiri(x["Open"].iat[t + 1], x["Close"].iat[t + h], car.iat[t + 1], car.iat[t + h]) - \
                        xu_getiri(V.xu, x.index[t + 1], x.index[t + h])
            sat.append(r)
    d = pd.DataFrame(sat)
    iyi, kotu = (d["surpriz"] > 0) & (d["tepki"] > 0), (d["surpriz"] < 0) & (d["tepki"] < 0)
    out = {}
    for dn in DN:
        m = d["donem"] == dn
        out[dn] = {ad: {f"f{h}": ozet(d.loc[m & q, f"f{h}"], d.loc[m & q, "tarih"]) for h in (20, 60)}
                   for ad, q in (("iyi", iyi), ("kotu", kotu), ("hepsi", d["surpriz"].notna()))}
    g = lambda ad, y: bool(all(out[dn][ad]["f60"]["n"] >= 30 and y * out[dn][ad]["f60"]["ort"] > 0
                               and y * (out[dn][ad]["f60"]["ort"] - out[dn]["hepsi"]["f60"]["ort"]) > 0 for dn in DN))
    return dict(donemler=out, iyi_gecti=g("iyi", 1), kotu_gecti=g("kotu", -1), olay=len(d), hisse=int(d["sembol"].nunique()))


# ------------------------------------------------------------------ T2
def aylik(V, puan):
    ay = sorted(puan)
    G = {}
    for a, b in zip(ay, ay[1:]):
        r = {}
        for s in puan[a].index:
            x, car = V.d[s], V.k[s]
            i, j = x.index.searchsorted(a, side="right"), x.index.searchsorted(b, side="right")
            if j >= len(x) or i >= j or (x.index[i] - a).days > 7 or V.sup[s].iloc[i:j + 1].any():
                continue
            r[s] = (x["Open"].iat[i], x["Open"].iat[j], car.iat[i], car.iat[j])
        G[a] = (r, float(V.xu["Open"].iloc[V.xu.index.searchsorted(b, side="right")] / V.xu["Open"].iloc[V.xu.index.searchsorted(a, side="right")] - 1)
                if V.xu.index.searchsorted(b, side="right") < len(V.xu) else np.nan)
    return G


def portfoy(G, secim):
    out, ay, once = [], sorted(G), set()
    for k, a in enumerate(ay):
        sec = [s for s in secim[a] if s in G[a][0]]
        sonra = set(secim[ay[k + 1]]) if k + 1 < len(ay) else set()
        r = []
        for s in sec:
            o0, o1, k0, k1 = G[a][0][s]
            al = o0 if s in once else alis_fiyati(o0, k0) * (1 + KOMISYON)
            sat = o1 if s in sonra else satis_fiyati(o1, k1) * (1 - KOMISYON)
            r.append(sat / al - 1)
        out.append(np.mean(r) if r else np.nan)
        once = set(sec)
    return pd.Series(out, index=ay)


def t2(V, puan):
    G = aylik(V, puan)
    kap = {a: p[p[["kazanc", "deger"]].notna().any(axis=1)] for a, p in puan.items()}
    sec = {"uc": {}, "guc": {}, "kazanc": {}, "deger": {}}
    for a, p in kap.items():
        n = max(3, round(len(p) / 5))
        q = p.fillna(50.0)
        for ad, v in (("uc", q[["guc", "kazanc", "deger"]].mean(axis=1)), ("guc", q["guc"]), ("kazanc", q["kazanc"]), ("deger", q["deger"])):
            sec[ad][a] = list(v.sort_values(ascending=False, kind="stable").index[:n])
    ay = [a for a in sorted(G) if len(kap[a]) >= 20]
    xu = pd.Series({a: G[a][1] for a in ay})
    evr = pd.Series({a: np.mean([v[1] / v[0] - 1 for s, v in G[a][0].items() if s in kap[a].index]) for a in ay})
    G = {a: G[a] for a in ay}
    P = {ad: portfoy(G, v) for ad, v in sec.items()}
    dn = pd.Series([donem(a + pd.Timedelta(days=1)) for a in ay], index=ay)
    out = {"ay": len(ay), "ort_evren": float(np.mean([len(kap[a]) for a in ay])), "ilk_ay": f"{ay[0]:%Y-%m}"}
    for ad, p in P.items():
        out[ad] = {d: dict(xu=ozet((p - xu)[dn == d], p[dn == d].index, "M"), evren=ozet((p - evr)[dn == d], p[dn == d].index, "M"),
                           yillik=float((1 + p[dn == d].dropna()).prod() ** (12 / max(1, (dn == d).sum())) - 1),
                           xu_yillik=float((1 + xu[dn == d].dropna()).prod() ** (12 / max(1, (dn == d).sum())) - 1),
                           dusus=float(((1 + p[dn == d].fillna(0)).cumprod() / (1 + p[dn == d].fillna(0)).cumprod().cummax() - 1).min())) for d in DN}
        out[ad]["ort"] = float(p.mean())
    out["gecti"] = bool(all(out["uc"][d][k]["ort"] > 0 for d in DN for k in ("xu", "evren")) and out["uc"]["ort"] > out["guc"]["ort"])
    return out


# ------------------------------------------------------------------ T3 ve T4
def _bacak(o, h, l, c, i, zk, hd):
    son = min(i + SURE, len(o))
    for j in range(i, son):
        if l[j] <= zk:
            return min(o[j], zk), j
        if h[j] >= hd:
            return max(o[j], hd), j
    return c[son - 1], son - 1


def sim(o, h, l, c, car, i, zk, h1, h2):
    """i: giriş günü (açılış). Dönüş: (net getiri, R) ya da None."""
    g = o[i]
    if not zk < g < h1:
        return None
    r = [float(net_getiri(g, f, car[i], car[j])) for f, j in (_bacak(o, h, l, c, i, zk, z) for z in (h1, h2))]
    return np.mean(r), np.mean(r) / ((g - zk) / g)


def hisse_isi(arg):
    s, d, car, sup, uye, pn, son_ay = arg
    x = T.hazirla(d)
    o, h, l, c, car, sup = x["Open"].to_numpy(), x["High"].to_numpy(), x["Low"].to_numpy(), x["Close"].to_numpy(), car.to_numpy(), sup.to_numpy()
    a, idx = x["ATR"].to_numpy(), x.index
    dn = np.array([donem(t) for t in idx])
    rng = np.random.default_rng(zlib.crc32(s.encode()))
    olabilir = np.array([i for i in range(260, len(x) - SURE - 1) if uye[i]])
    al, hafta, sen, sev, bant, once = [], [], [], [], [], (None, None)
    sg = PI.sigma(x["Close"]).to_numpy()
    for i in olabilir:
        ok = T.oku(x, i)
        dun = once[1] if once[0] == i - 1 else T.oku(x, i - 1)
        once = (i, ok)
        k = KR.karar(ok, dun, pn[i])
        temiz = not sup[i + 1:i + SURE + 1].any()
        if k["karar"] == "AL" and temiz:
            p = k["plan"]
            r = sim(o, h, l, c, car, i + 1, p["stop"], p["h1"], p["h2"])
            if r:
                u = [(z - o[i + 1]) / a[i] for z in (p["stop"], p["h1"], p["h2"])]
                aday = olabilir[(dn[olabilir] == dn[i]) & (abs(olabilir - i) > SURE)]
                kr = []
                for q in rng.choice(aday, min(KONTROL_N, len(aday)), replace=False) if len(aday) else []:
                    if not sup[q + 1:q + SURE + 1].any():
                        z = sim(o, h, l, c, car, q + 1, *(o[q + 1] + w * a[q] for w in u))
                        if z:
                            kr.append(z[1])
                al.append(dict(sembol=s, tarih=idx[i], donem=dn[i], kod=k["kod"], net=r[0], R=r[1], kontrol=np.mean(kr) if kr else np.nan))
        if i % 5 == 0 and temiz:
            hafta.append(dict(sembol=s, tarih=idx[i], donem=dn[i], karar=k["karar"], giris=idx[i + 1], cikis=idx[i + SURE],
                              net=float(net_getiri(o[i + 1], c[i + SURE], car[i + 1], car[i + SURE]))))
            for n in (0, 1):
                if len(ok["direnc"]) > n and len(ok["destek"]) > n:
                    ust, alt = ok["direnc"][n]["alt"], ok["destek"][n]["ust"]
                    y = 2
                    for j in range(i + 1, i + SURE + 1):
                        uu, dd = h[j] >= ust, l[j] <= alt
                        if uu or dd:
                            y = 1 if dd and (not uu or o[j] <= alt or (o[j] < ust and c[j] < o[j])) else 0
                            break
                    sen.append(dict(tarih=idx[i], donem=dn[i], u=(ust - c[i]) / a[i], d=(c[i] - alt) / a[i], y=y))
            bant.append(dict(donem=dn[i], **{f"z{h_}": float(np.log(c[i + h_] / c[i]) / (sg[i] * np.sqrt(h_))) for h_ in (5, 20)}))
            sev += seviye_olaylari(x, i, h, l, c, float(a[i]), dn[i])
    return al, hafta, sen, sev, bant


def guc_sinifi(p):
    return int(np.searchsorted(T.ESIK[T.SURUM][1:], p, side="right"))


def seviye_olaylari(x, i, h, l, c, a, dn):
    """T5: her yanda en yakın 5 bölge (puan >= 0,75). deg: 20 günde değdi mi; son: 0 döndü, 1 kırıldı, 2 kararsız, -1 değmedi/izlenemedi."""
    out = []
    dr, ds, _ = T.seviyeler(x, i, T.ESIK[T.SURUM][0])
    for yn, bs in ((1, dr[:5]), (-1, ds[:5])):
        for b in bs:
            yakin, uzak = (b["alt"], b["ust"]) if yn > 0 else (b["ust"], b["alt"])
            deg = next((j for j in range(i + 1, i + SURE + 1) if (h[j] >= yakin if yn > 0 else l[j] <= yakin)), None)
            son = -1
            if deg is not None and deg + 9 < len(c):
                son = 2
                for j in range(deg, deg + 10):
                    if yn * (c[j] - uzak) > 0.25 * a:
                        son = 1
                        break
                    if yn * (yakin - c[j]) >= a:
                        son = 0
                        break
            out.append(dict(tarih=x.index[i], donem=dn, yon=yn, u=yn * (yakin - c[i]) / a, guc=guc_sinifi(b["puan"]), deg=int(deg is not None), son=son))
    return out


KENAR = np.array([0, .25, .5, 1, 1.5, 2, 3, 4, 6, 99.0])


def tablo_ogren(g):
    """Uzaklık kutularına göre (önce üst, önce alt, hiçbiri) oranı; az örnekli kutu komşularıyla düzleştirilir."""
    n = len(KENAR) - 1
    s = np.zeros((n, n, 3))
    np.add.at(s, (np.clip(np.digitize(g["u"], KENAR) - 1, 0, n - 1), np.clip(np.digitize(g["d"], KENAR) - 1, 0, n - 1), g["y"]), 1)
    out = np.zeros_like(s)
    for i in range(n):
        for j in range(n):
            t = s[i, j].copy()
            kom = s[max(0, i - 1):i + 2, max(0, j - 1):j + 2].sum(axis=(0, 1))
            t = t + 30 * (kom + 1) / (kom.sum() + 3)
            out[i, j] = t / t.sum()
    return out


def tablo_bak(tb, u, d):
    n = len(KENAR) - 1
    return tb[np.clip(np.digitize(u, KENAR) - 1, 0, n - 1), np.clip(np.digitize(d, KENAR) - 1, 0, n - 1)]


def t4(sen):
    g = sen[sen["donem"] == "gelistirme"]
    tb = tablo_ogren(g)
    taban = np.bincount(g["y"], minlength=3) / len(g)
    out = {}
    for dn in ("dogrulama", "son_sinav"):
        z = sen[sen["donem"] == dn]
        p, y = tablo_bak(tb, z["u"].to_numpy(), z["d"].to_numpy()), np.eye(3)[z["y"].to_numpy()]
        sap, kut = [], []
        for k in range(3):
            q = pd.qcut(p[:, k], 10, labels=False, duplicates="drop")
            t = pd.DataFrame(dict(q=q, p=p[:, k], y=y[:, k])).groupby("q").agg(n=("p", "size"), p=("p", "mean"), y=("y", "mean"))
            sap.append(float((abs(t["p"] - t["y"]) * t["n"]).sum() / t["n"].sum()))
            kut.append(t.round(3).values.tolist())
        out[dn] = dict(n=len(z), brier=float(((p - y) ** 2).sum(axis=1).mean()), brier_taban=float(((taban - y) ** 2).sum(axis=1).mean()),
                       sapma=float(np.mean(sap)), kutular=kut)
    return dict(donemler=out, tablo=tb.round(4).tolist(), kenar=KENAR.tolist(), taban=taban.tolist(),
                gecti=bool(all(v["brier"] < v["brier_taban"] and v["sapma"] <= 0.05 for v in out.values())))


def t5(sev):
    """(a) değme tablosu uzaklık kutusuna, (b) dönme tablosu güç sınıfına göre; ikisi de yalnız geliştirmede öğrenilir."""
    s = sev.copy()
    s["kutu"] = np.clip(np.digitize(s["u"], KENAR) - 1, 0, len(KENAR) - 2)
    g = s[s["donem"] == "gelistirme"]
    dt = g.groupby(["yon", "kutu"])["deg"].agg(["mean", "size"])
    q = s[s["son"] >= 0]
    qg = q[q["donem"] == "gelistirme"]
    st = {(y, k): np.bincount(z["son"], minlength=3) / len(z) for (y, k), z in qg.groupby(["yon", "guc"])}
    out, d_ok, s_ok = {}, True, True
    for dn in DN:
        z, w = s[s["donem"] == dn], q[q["donem"] == dn]
        t = z.groupby(["yon", "kutu"])["deg"].agg(["mean", "size"])
        fark = (t["mean"] - dt["mean"].reindex(t.index)).abs()
        sd = float((fark * t["size"]).sum() / t["size"].sum())
        o = {(y, k): (np.bincount(v["son"], minlength=3) / len(v), len(v)) for (y, k), v in w.groupby(["yon", "guc"])}
        ss = float(sum(n * np.abs(p - st[a]).mean() for a, (p, n) in o.items()) / sum(n for _, n in o.values()))
        don = {k: float((w.loc[w["guc"] == k, "son"] == 0).mean()) for k in (0, 1, 2)}
        out[dn] = dict(n=len(z), degen=len(w), deg_sapma=sd, son_sapma=ss, donme=don, ayrinti={f"{y}_{k}": [round(float(v), 4) for v in p] + [n] for (y, k), (p, n) in o.items()})
        if dn != "gelistirme":
            d_ok, s_ok = d_ok and sd <= 0.05, s_ok and ss <= 0.05
    fark = [out[dn]["donme"][2] - out[dn]["donme"][0] for dn in DN]
    return dict(donemler=out, degme={f"{y}_{k}": [round(float(r["mean"]), 4), int(r["size"])] for (y, k), r in dt.iterrows()},
                sonuc={f"{y}_{k}": [round(float(v), 4) for v in p] for (y, k), p in st.items()}, degme_gecti=bool(d_ok), sonuc_gecti=bool(s_ok),
                guclu_daha_cok_doner=bool(min(fark) >= 0.03), guclu_farki=fark)


def t6(b):
    pay = {dn: {f"z{h}": float((b.loc[b["donem"] == dn, f"z{h}"].dropna().abs() <= 1).mean()) for h in (5, 20)} for dn in DN}
    return dict(pay=pay, **{f"gecti{h}": bool(all(0.63 <= pay[dn][f"z{h}"] <= 0.73 for dn in ("dogrulama", "son_sinav"))) for h in (5, 20)})


def t3(al, hafta, xu):
    out = {}
    hafta = hafta.copy()
    hafta["fazla"] = hafta["net"] - np.array([xu_getiri(xu, g, c) for g, c in zip(hafta["giris"], hafta["cikis"])])
    for dn in DN:
        a, w = al[al["donem"] == dn], hafta[hafta["donem"] == dn]
        a = a[a["kontrol"].notna()]
        out[dn] = dict(AL=dict(**ozet(a["R"], a["tarih"]), kontrol=float(a["kontrol"].mean()), isabet=float((a["net"] > 0).mean()), net=float(a["net"].mean())),
                       **{f"AL_{k}": dict(n=len(q), R=float(q["R"].mean()), kontrol=float(q["kontrol"].mean())) for k, q in a.groupby("kod")},
                       hafta={k: ozet(q["fazla"], q["tarih"]) for k, q in w.groupby("karar")}, hepsi=ozet(w["fazla"], w["tarih"]))
    al_g = all(out[d]["AL"]["n"] >= 30 and out[d]["AL"]["ort"] > 0 and out[d]["AL"]["ort"] - out[d]["AL"]["kontrol"] >= 0.10 for d in DN)
    uz_g = all("UZAK DUR" in out[d]["hafta"] and out[d]["hafta"]["UZAK DUR"]["ort"] < min(0, out[d]["hepsi"]["ort"]) for d in DN)
    return dict(donemler=out, al_gecti=bool(al_g), uzak_gecti=bool(uz_g))


def isler(V, puan, uclu):
    """Her hissenin günlük üyeliği (o ayın likit-50'si) ve o gün geçerli, geçen ay sonundan kalan puanı."""
    ay = pd.DatetimeIndex(sorted(puan))
    for s, d in V.d.items():
        yer = ay.searchsorted(d.index, side="left") - 1                 # ay sonu gününün kendisi bir önceki listeyi kullanır
        uye = np.array([j >= 0 and s in V.ev[ay[j]][:50] for j in yer]) & (d.index >= OLCUM_BAS)
        if not uye.any():
            continue
        def pn(j):
            p = puan[ay[j]]
            if s not in p.index:
                return None
            r = p.loc[s]
            return KR.puan(r["guc"], r["kazanc"], r["deger"]) if uclu else (float(r["guc"]) if np.isfinite(r["guc"]) else None)
        kay = {j: pn(j) for j in set(yer[uye])}
        yield s, d, V.k[s].reindex(d.index), V.sup[s], uye, [kay.get(j) for j in yer], None


def v1():
    """İşlem havuzunun başlangıcı: bu rapor (RAPOR_39) seviye sürümü 1 ile ölçüldü; sürüm 2 kurum_v2.py'dedir."""
    T.SURUM = 1


def main():
    V = Veri()
    print("hisse", len(V.d), "bilanço olayı", len(V.kz), V.kz["sembol"].nunique(), flush=True)
    puan = V.puanlar()
    out = {"t1": t1(V)}
    print("T1", json.dumps(out["t1"], default=str)[:3000], flush=True)
    out["t2"] = t2(V, puan)
    print("T2", json.dumps(out["t2"], default=str)[:4000], flush=True)
    with ProcessPoolExecutor(initializer=v1) as ex:
        r = list(ex.map(hisse_isi, isler(V, puan, out["t2"]["gecti"])))
    al, hafta, sen, sev, bant = (pd.DataFrame([e for q in r for e in q[k]]) for k in range(5))
    al.to_parquet(TEMEL / "kurum_al.parquet")
    out["t3"], out["t4"], out["t5"], out["t6"] = t3(al, hafta, V.xu), t4(sen), t5(sev), t6(bant)
    SONUC.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("T3", json.dumps(out["t3"], default=str)); print("T4", {k: {a: b for a, b in v.items() if a != "kutular"} for k, v in out["t4"]["donemler"].items()}, out["t4"]["gecti"])
    print("T5", json.dumps(out["t5"], default=str))
    print("T6", json.dumps(out["t6"], default=str))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
