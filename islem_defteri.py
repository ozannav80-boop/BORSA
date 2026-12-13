"""İşlem planı v2 canlı defteri (PLAN.md madde 29).

Akşam defteri her iş günü evrendeki her sembol için kısa ve uzun vade kararını islem_plani_defteri.csv'ye yazar
(o güne kadarki veriyle). Puanlama yalnızca kayıttan SONRAKİ günlerin fiyatıyla ve geçmiş ölçümle (RAPOR_28) aynı
kurallarla yapılır: tetik, giriş ertesi açılış, kısa vadede stop / TP1 / 5 gün, uzun vadede TP1 / haftalık kapanışla
stop / 40 gün, maliyet gidiş-dönüş %0,30, endekse göre fark. En az 30 tamamlanmış işlem olmadan sonuç söylenmez.
"""
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

DEFTER = Path(__file__).with_name("islem_plani_defteri.csv")
ALAN = ["kayit", "veri_gunu", "sembol", "vade", "durum", "kapanis", "atr", "bant_alt", "bant_ust", "giris", "stop", "tp1",
        "tp2", "rr"]
CANLI_BAS = pd.Timestamp("2026-12-11")
MIN_N = 30
OLCULEN = ("simdi_al", "bekleme_emri", "kirilimda_al", "aciga_satis")


def kayit(sembol, d, bist=True):
    """Bugünün iki kararı (d: gösterge kolonlu). Dönüş: [satır, satır]."""
    import islem_plani as P
    from seviyeler import trend_cizgileri
    try:
        tc = trend_cizgileri(d)
    except Exception:
        tc = None
    out = []
    har = P.ortak_harita(d, tc)
    for prm in (P.KISA, P.UZUN):
        s = P.plan_hesapla(d, tc, prm, bist=bist, sembol=sembol, harita=har)
        k = P.kart(s, d, bist, sembol, olasilik=False)
        p = k["plan"] or {}
        b = p.get("bant") or (None, None)
        out.append({"veri_gunu": f"{pd.Timestamp(d.index[-1]):%Y-%m-%d}", "sembol": sembol, "vade": prm["ad"],
                    "durum": k["durum"], "kapanis": round(float(d["Close"].iloc[-1]), 4), "atr": round(float(k["atr"]), 4),
                    "bant_alt": b[0], "bant_ust": b[1], "giris": p.get("giris"), "stop": p.get("stop"), "tp1": p.get("tp1"),
                    "tp2": p.get("tp2"), "rr": p.get("rr")})
    return out


def yaz(satirlar, dosya=None, bas=CANLI_BAS):
    """Yazılan satır sayısı; hata −1. Aynı sembol + gün + vade bir kez."""
    dosya = Path(dosya or DEFTER)
    try:
        eski = pd.read_csv(dosya, dtype=str, encoding="utf-8-sig") if dosya.exists() else None
        yeni = [r for r in satirlar or [] if pd.Timestamp(r["veri_gunu"]) >= bas and not (
            eski is not None and ((eski["sembol"] == r["sembol"]) & (eski["veri_gunu"] == r["veri_gunu"])
                                  & (eski["vade"] == r["vade"])).any())]
        if not yeni:
            return 0
        bas_yaz = not dosya.exists()
        zaman = f"{datetime.now(timezone.utc) + timedelta(hours=3):%Y-%m-%d %H:%M}"
        with open(dosya, "a", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=ALAN)
            if bas_yaz:
                w.writeheader()
            for r in yeni:
                z = dict(r, kayit=zaman)
                w.writerow({k: ("" if z.get(k) is None else z.get(k)) for k in ALAN})
        return len(yeni)
    except Exception:
        return -1


def puanla(ohlc, endeks, dosya=None):
    """ohlc: {sembol: OHLCV}; endeks: {sembol: endeks kapanışı}. Dönüş {kayit, kisa: {...}, uzun: {...}}."""
    from gostergeler import gostergeler
    from olcum.altyapi import endeks_donemi_getirisi, simule
    from olcum.islem_plani_testi import sert_dizisi, simule_uzun, tetik_gunleri
    import islem_plani as P
    dosya = Path(dosya or DEFTER)
    bos = lambda: {"n": 0, "bekleyen": 0, "tetiksiz": 0, "ort": None, "fark": None, "hedef_once": None, "min_n": MIN_N,
                   "gecti": None, "durum": {}}
    out = {"kayit": 0, "kisa": bos(), "uzun": bos()}
    if not dosya.exists():
        return out
    df = pd.read_csv(dosya, dtype={"veri_gunu": str, "sembol": str, "vade": str, "durum": str}, encoding="utf-8-sig")
    out["kayit"] = len(df)
    tum = {"kisa": [], "uzun": []}
    hazir = {}
    for _, r in df[df["durum"].isin(OLCULEN)].iterrows():
        v, z = r.vade, out[r.vade]
        x0 = ohlc.get(r.sembol)
        t_ = pd.Timestamp(r.veri_gunu)
        if x0 is None or t_ not in x0.index:
            z["bekleyen"] += 1
            continue
        if r.sembol not in hazir:
            x = gostergeler(x0)
            hazir[r.sembol] = (x, sert_dizisi(x))
        x, sg = hazir[r.sembol]
        t = x.index.get_loc(t_)
        prm = P.KISA if v == "kisa" else P.UZUN
        kart = pd.DataFrame({"durum": [r.durum], "giris": [float(r.giris)], "b_alt": [float(r.bant_alt)],
                             "b_ust": [float(r.bant_ust)]}, index=[t_])
        if r.durum == "simdi_al":
            j = t
        else:
            j = int(tetik_gunleri(x, kart, sg, prm["tetik"], kural=P.SURUM)[0])     # kartta yazan tetik
            if j < 0:
                if t + prm["tetik"] < len(x) - 1:
                    z["tetiksiz"] += 1           # süresi içinde tetiklenmedi: işlem yok
                else:
                    z["bekleyen"] += 1
                continue
        yon = -1 if r.durum == "aciga_satis" else 1
        if v == "kisa":
            tr = simule(x, [j], [yon], [float(r.stop)], [float(r.tp1)], prm["sure"])
        else:
            tr = simule_uzun(x, [j], [float(r.stop)], [float(r.tp1)], prm["sure"])
        if not len(tr):
            z["bekleyen"] += 1
            continue
        a = tr.iloc[0]
        e = endeks.get(r.sembol)
        eg = None
        if e is not None:
            eg = float(endeks_donemi_getirisi(e, pd.Series([x.index[j]]), pd.Series([x.index[j + int(a.gun)]]))[0])
        fz = None if eg is None or not np.isfinite(eg) else (a.getiri + eg if yon < 0 else a.getiri - eg)
        tum[v].append((r.durum, float(a.getiri), fz, a.sonuc))
    for v in ("kisa", "uzun"):
        T, z = tum[v], out[v]
        if not T:
            continue
        g = np.array([t[1] for t in T])
        fk = np.array([t[2] for t in T if t[2] is not None])
        h, s = sum(t[3] == "hedef" for t in T), sum(t[3] == "stop" for t in T)
        z.update(n=len(T), ort=float(g.mean()), fark=float(fk.mean()) if len(fk) else None,
                 hedef_once=h / (h + s) if h + s else None,
                 durum={d: sum(t[0] == d for t in T) for d in OLCULEN if any(t[0] == d for t in T)})
        if len(T) >= MIN_N and z["fark"] is not None:
            z["gecti"] = bool(z["ort"] > 0 and z["fark"] > 0)
    return out


def _yz(x):
    return "—" if x is None else f"%{x * 100:+.2f}".replace(".", ",")


def karne_cumlesi(k):
    """Canlı karne için iki vadenin tek satırı."""
    if not k or not k.get("kayit"):
        return "İşlem planı v2 defteri: henüz kayıt yok; akşam defteri her iş günü iki vadenin kararını yazar."
    par = [f"İşlem planı v2 defteri: {k['kayit']} karar kayıtlı."]
    for v, ad in (("kisa", "Kısa vade"), ("uzun", "Uzun vade")):
        z = k.get(v) or {}
        if z.get("gecti") is True:
            par.append(f"{ad} canlıda tuttu ({z['n']} işlem, endekse göre {_yz(z['fark'])}).")
        elif z.get("gecti") is False:
            par.append(f"{ad} canlıda tutmadı ({z['n']} işlem, endekse göre {_yz(z['fark'])}).")
        else:
            par.append(f"{ad}: {z.get('n', 0)}/{MIN_N} işlem tamamlandı"
                       + (f", şimdilik endekse göre {_yz(z['fark'])}" if z.get("fark") is not None else "")
                       + "; karar için veri birikiyor.")
    return " ".join(par)
