"""Grafik okuması senaryo karnesi (PLAN.md madde 24; şartlar ölçümden önce yazıldı).

Akşam defteri her iş günü ozet.grafik_okuma()'yı evrendeki her sembol için senaryo_defteri.csv'ye yazar.
Puanlama yalnızca kayıttan SONRAKİ günlerin fiyatıyla yapılır:
  A) Alım kurulumu: kart "alım düşünülebilir" dediğinde ertesi gün açılıştan giriş; zarar kes / satış yeri / 10 gün.
     Karar ölçütü: en az 30 işlemde maliyet sonrası ortalama > 0 ve endekse göre ortalama fark > 0.
  B) Senaryo isabeti (bilgi): 5 gün içinde önce satış yerine mi çıktı, alım yerinin altında mı kapandı?
"""
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

DEFTER = Path(__file__).with_name("senaryo_defteri.csv")
ALAN = ["kayit", "veri_gunu", "sembol", "kapanis", "atr", "alim_alt", "alim_ust", "stop", "satis", "kirilim", "hedef2",
        "kod", "momentum", "alim_sinyali"]
CANLI_BAS = pd.Timestamp("2026-12-11")
A_UFUK, B_UFUK = 10, 5
A_MALIYET = 0.002
A_MIN_N = 30


def kayit(sembol, d, bist=True):
    """Bugünün okuması (d: gösterge kolonlu, son satır = son kapanış). Dönüş: deftere yazılacak satır ya da None."""
    import ozet as O
    from seviyeler import trend_cizgileri
    try:
        tc = trend_cizgileri(d)
    except Exception:
        tc = None
    ok = O.grafik_okuma(d, tc, bist)
    p = ok["plan"]
    return {"veri_gunu": f"{pd.Timestamp(d.index[-1]):%Y-%m-%d}", "sembol": sembol, "kapanis": round(float(d["Close"].iloc[-1]), 4),
            "atr": round(float(p["atr"]), 4), "alim_alt": p["alim_alt"], "alim_ust": p["alim_ust"], "stop": p["stop"],
            "satis": p["hedef1"], "kirilim": p["kirilim"], "hedef2": p["hedef2"], "kod": ok["kod"], "momentum": ok["mom_yon"],
            "alim_sinyali": int(bool(ok["alim_sinyali"]))}


def yaz(satir, dosya=None, bas=CANLI_BAS):
    """1: yazıldı, 0: zaten var / canlı başlangıçtan önce, -1: hata."""
    dosya = Path(dosya or DEFTER)
    try:
        if satir is None or pd.Timestamp(satir["veri_gunu"]) < bas:
            return 0
        if dosya.exists():
            eski = pd.read_csv(dosya, dtype=str, encoding="utf-8-sig")
            if ((eski["sembol"] == satir["sembol"]) & (eski["veri_gunu"] == satir["veri_gunu"])).any():
                return 0
        yeni = not dosya.exists()
        z = dict(satir, kayit=f"{datetime.now(timezone.utc) + timedelta(hours=3):%Y-%m-%d %H:%M}")
        with open(dosya, "a", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=ALAN)
            if yeni:
                w.writeheader()
            w.writerow({k: ("" if z.get(k) is None else z.get(k)) for k in ALAN})
        return 1
    except Exception:
        return -1


def _f(x):
    try:
        v = float(x)
        return v if np.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _islem(x, t, stop, hedef, ufuk=A_UFUK, maliyet=A_MALIYET):
    """t: kayıt gününün konumu. Ertesi gün açılış girişi. Dönüş (getiri, çıkış konumu, sonuç) ya da None (vadesi dolmadı)."""
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    if t + ufuk >= len(c):
        return None
    g = o[t + 1]
    for k in range(1, ufuk + 1):
        j = t + k
        if o[j] <= stop:
            return o[j] / g - 1 - maliyet, j, "stop"
        if o[j] >= hedef:
            return o[j] / g - 1 - maliyet, j, "hedef"
        if l[j] <= stop:
            return stop / g - 1 - maliyet, j, "stop"
        if h[j] >= hedef:
            return hedef / g - 1 - maliyet, j, "hedef"
    return c[t + ufuk] / g - 1 - maliyet, t + ufuk, "sure"


def _senaryo(x, t, alim_alt, satis, ufuk=B_UFUK):
    """5 gün içinde önce hangisi: 'yukari' (yüksek ≥ satış), 'asagi' (kapanış < alım alt), 'yatay'. None: vadesi dolmadı."""
    h, c = x["High"].to_numpy(float), x["Close"].to_numpy(float)
    if t + ufuk >= len(c):
        return None
    for j in range(t + 1, t + ufuk + 1):
        if h[j] >= satis:
            return "yukari"
        if c[j] < alim_alt:
            return "asagi"
    return "yatay"


def puanla(ohlc, endeks, dosya=None):
    """ohlc: {sembol: OHLC DataFrame (tarih indeksli, normalize)}; endeks: {sembol: endeks kapanış serisi}.
    Dönüş: {"kayit": n, "A": {...}, "B": {...}} (PLAN.md 24)."""
    dosya = Path(dosya or DEFTER)
    bos = {"kayit": 0, "A": {"n": 0, "bekleyen": 0, "ort": None, "fark": None, "hedef_orani": None, "min_n": A_MIN_N, "gecti": None},
           "B": {"n": 0, "bekleyen": 0, "yukari": 0, "asagi": 0, "yatay": 0, "beklenen_yukari": None}}
    if not dosya.exists():
        return bos
    df = pd.read_csv(dosya, dtype={"veri_gunu": str, "sembol": str, "kod": str}, encoding="utf-8-sig")
    out = bos
    out["kayit"] = len(df)
    A, B = [], []
    beklenen = []
    for _, r in df.iterrows():
        x = ohlc.get(r.sembol)
        t_ = pd.Timestamp(r.veri_gunu)
        if x is None or t_ not in x.index:
            out["B"]["bekleyen"] += 1
            continue
        t = x.index.get_loc(t_)
        alim_alt, satis, stop, c0 = _f(r.alim_alt), _f(r.satis), _f(r.stop), _f(r.kapanis)
        if alim_alt is not None and satis is not None:
            s = _senaryo(x, t, alim_alt, satis)
            if s is None:
                out["B"]["bekleyen"] += 1
            else:
                B.append(s)
                if satis > alim_alt:
                    beklenen.append(min(max((c0 - alim_alt) / (satis - alim_alt), 0.0), 1.0))
        if int(r.alim_sinyali or 0) == 1 and stop is not None and satis is not None:
            z = _islem(x, t, stop, satis)
            if z is None:
                out["A"]["bekleyen"] += 1
                continue
            g, j, sonuc = z
            e = endeks.get(r.sembol)
            eg = None
            if e is not None:
                ee = e[e.index <= x.index[j]]
                gi = e[e.index <= x.index[t + 1]]
                if len(ee) and len(gi):   # endeks: giriş günü kapanışından çıkış günü kapanışına (yaklaşık)
                    eg = float(ee.iloc[-1] / gi.iloc[-1] - 1)
            A.append((g, None if eg is None else g - eg, sonuc))
    if A:
        g = np.array([a[0] for a in A])
        fk = np.array([a[1] for a in A if a[1] is not None])
        out["A"].update(n=len(A), ort=float(g.mean()), fark=float(fk.mean()) if len(fk) else None,
                        hedef_orani=float(np.mean([a[2] == "hedef" for a in A])))
        if len(A) >= A_MIN_N and out["A"]["fark"] is not None:
            out["A"]["gecti"] = bool(out["A"]["ort"] > 0 and out["A"]["fark"] > 0)
    if B:
        out["B"].update(n=len(B), yukari=B.count("yukari"), asagi=B.count("asagi"), yatay=B.count("yatay"),
                        beklenen_yukari=float(np.mean(beklenen)) if beklenen else None)
    return out


def karne_cumlesi(k):
    """Panel için tek satır."""
    if not k or not k.get("kayit"):
        return "Senaryo karnesi: henüz kayıt yok; akşam defteri her iş günü yazar."
    A, B = k["A"], k["B"]
    par = [f"Senaryo karnesi: {k['kayit']} okuma kayıtlı."]
    if B["n"]:
        par.append(f"5 günde önce satış yerine çıkan %{B['yukari'] / B['n'] * 100:.0f}, alım yerinin altına inen "
                   f"%{B['asagi'] / B['n'] * 100:.0f} ({B['n']} okuma"
                   + (f"; şansla beklenen yukarı %{B['beklenen_yukari'] * 100:.0f}" if B["beklenen_yukari"] is not None else "") + ").")
    if A["gecti"] is True:
        par.append(f"Alım kurulumu canlıda tuttu ({A['n']} işlem, ortalama %{A['ort'] * 100:+.2f}).")
    elif A["gecti"] is False:
        par.append(f"Alım kurulumu canlıda tutmadı ({A['n']} işlem, ortalama %{A['ort'] * 100:+.2f}).")
    else:
        par.append(f"Alım kurulumu: {A['n']}/{A['min_n']} işlem tamamlandı"
                   + (f", şimdilik ortalama %{A['ort'] * 100:+.2f}" if A["ort"] is not None else "") + "; karar için veri birikiyor.")
    return " ".join(par)


GECMIS = Path(__file__).with_name("olcum") / "sonuclar" / "grafik_okuma_istatistik.json"
_GECMIS_DON = ("gelistirme", "dogrulama", "son_sinav")


def gecmis_oku(dosya=None):
    """Geçmiş ölçüm sonucu (PLAN.md 25, RAPOR_24) ya da None."""
    import json
    try:
        return json.loads(Path(dosya or GECMIS).read_text(encoding="utf-8"))
    except Exception:
        return None


def _yz(x):
    return "—" if x is None else f"%{x * 100:+.2f}".replace(".", ",")


def gecmis_cumlesi(g):
    """Panel için tek satır: alım kurulumu 2018'den beri geçmiş veride ne yaptı."""
    if not g or "gecti" not in g:
        return "Alım kurulumu geçmiş veride henüz ölçülmedi."
    z = [g[d]["olay"] for d in _GECMIS_DON]
    n = sum(x["n"] for x in z)
    ort = " / ".join(_yz(x["ort"]) for x in z)
    fz = " / ".join(_yz(x["fazla"]) for x in z)
    bas = "geçmişte tuttu" if g["gecti"] else "geçmişte ölçüldü, tutmadı"
    return (f"Alım kurulumu {bas} (2018'den beri {n} işlem, RAPOR_24): işlem başı ortalama {ort}, endekse göre {fz} "
            f"(2018–2023 / 2024–2025 / son 12 ay; maliyet sonrası).")


def ozet_satiri(g, k):
    """Özet ekranı için kısa tek satır: geçmiş ölçüm ve canlı karnenin durumu (sayı yığını yok; ayrıntı Canlı karne'de)."""
    if g and g.get("gecti") is False:
        par = ["Bu okumayla alım geçmişte ölçüldü, endeksi geçmedi: çizgileri harita olarak kullan."]
    elif g and g.get("gecti"):
        par = ["Bu okumayla alım geçmişte endeksi geçti."]
    else:
        par = ["Bu okuma henüz ölçülmedi."]
    A = (k or {}).get("A") or {}
    if A.get("gecti") is True:
        par.append(f"Canlıda tuttu ({A['n']} işlem).")
    elif A.get("gecti") is False:
        par.append(f"Canlıda tutmadı ({A['n']} işlem).")
    elif A:
        par.append(f"Canlı karne: {A.get('n', 0)}/{A.get('min_n', 30)} işlem, veri birikiyor.")
    return " ".join(par)


GECMIS_V2 = Path(__file__).with_name("olcum") / "sonuclar" / "grafik_okuma_v2_istatistik.json"


def v2_cumlesi(g):
    """Canlı karne için tek satır: v2 (güçlü seviye + onay, PLAN.md 26, RAPOR_25) geçmişte ne yaptı. Yoksa ""."""
    if not g or "gecti" not in g:
        return ""
    z = [g[d]["olay"] for d in _GECMIS_DON]
    fz = " / ".join(_yz(x["fazla"]) for x in z)
    tb = " / ".join(_yz(g[d]["taban"]["fazla"]) for d in _GECMIS_DON)
    v1 = " / ".join(_yz(g[d]["v1"]["fazla"]) for d in _GECMIS_DON)
    bas = "geçti, ekrana alındı" if g["gecti"] else "geçmedi, ekrana alınmadı"
    return (f"Güçlendirilmiş okuma (v2: güçlü seviye + tutunma onayı) {bas} (RAPOR_25, {sum(x['n'] for x in z)} işlem): "
            f"endekse göre {fz}; rastgele gün {tb}; eski okuma {v1} (2018–2023 / 2024–2025 / son 12 ay).")


GECMIS_V3 = Path(__file__).with_name("olcum") / "sonuclar" / "grafik_okuma_v3_istatistik.json"


def v3_cumlesi(g):
    """Özet kartı için: v3 (PLAN.md 27, RAPOR_26) geçmişte ne yaptı. Yoksa ""."""
    if not g or "gecti" not in g:
        return ""
    z = [g[d]["olay"] for d in _GECMIS_DON]
    fz = " / ".join(_yz(x["fazla"]) for x in z)
    if g["gecti"]:
        return f"Bu alım kurulumu geçmişte tuttu (RAPOR_26, {sum(x['n'] for x in z)} işlem; endekse göre {fz})."
    return (f"Bu okumayla alım geçmişte ölçüldü, endeksi geçmedi (RAPOR_26, endekse göre {fz}): seviyeleri harita olarak "
            "kullan.")
