"""Motor tahmin defteri (canlı karne).

Panel her açılışta motorun o günkü kararını tahmin_defteri.csv'ye yazar (aynı sembol + aynı veri günü bir kez).
Eski biçimli (Aşama 4 öncesi) bir tahmin_defteri.csv varsa, ilk yazışta tahmin_defteri_eski.csv adıyla kenara alınır.
Vadesi dolan kararlar gerçekleşen fiyatla puanlanır. Hem nihai karar hem de kuralın "ham" görüşü puanlanır:
nihai karar BEKLE olsa bile ham görüşün canlı isabeti, eğitimde hiç görülmemiş yeni veride birikir.
"""
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

DEFTER = Path(__file__).with_name("tahmin_defteri.csv")
KOLON = ["kayit", "sembol", "veri_gunu", "fiyat", "kisa_sinyal", "kisa_ham", "kisa_olas", "kisa_stop", "kisa_hedef",
         "uzun_sinyal", "uzun_ham", "uzun_olas", "uzun_stop", "uzun_hedef", "ayar_tarihi"]
VADE = {"kisa": 2, "uzun": 20}


def deftere_yaz(sembol, karar, fiyat, dosya=None):
    """1: yazıldı, 0: zaten var, -1: hata."""
    dosya = Path(dosya or DEFTER)
    try:
        gun = karar.get("tarih")
        if not gun or not np.isfinite(float(fiyat)):
            return -1
        _eski_bicimi_kenara_al(dosya)
        if dosya.exists():
            eski = pd.read_csv(dosya, dtype=str, encoding="utf-8-sig")
            if ((eski["sembol"] == sembol) & (eski["veri_gunu"] == gun)).any():
                return 0
        k, u = karar["kisa"], karar["uzun"]
        satir = {"kayit": f"{datetime.now(timezone.utc) + timedelta(hours=3):%Y-%m-%d %H:%M}", "sembol": sembol, "veri_gunu": gun,
                 "fiyat": round(float(fiyat), 4), "kisa_sinyal": k["sinyal"], "kisa_ham": k.get("ham_sinyal", ""),
                 "kisa_olas": k.get("olasilik"), "kisa_stop": k.get("stop"), "kisa_hedef": k.get("hedef"),
                 "uzun_sinyal": u["sinyal"], "uzun_ham": u.get("ham_sinyal", ""), "uzun_olas": u.get("olasilik"),
                 "uzun_stop": u.get("stop"), "uzun_hedef": u.get("hedef"), "ayar_tarihi": karar.get("ayar_tarihi")}
        yeni = not dosya.exists()
        with open(dosya, "a", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=KOLON)
            if yeni:
                w.writeheader()
            w.writerow({k_: ("" if v is None else v) for k_, v in satir.items()})
        return 1
    except Exception:
        return -1


def _eski_bicimi_kenara_al(dosya):
    if not dosya.exists():
        return
    with open(dosya, encoding="utf-8-sig") as fh:
        baslik = fh.readline()
    if "kisa_sinyal" not in baslik:
        hedef = dosya.with_name(dosya.stem + "_eski.csv")
        if hedef.exists():
            hedef = dosya.with_name(f"{dosya.stem}_eski_{datetime.now():%Y%m%d%H%M%S}.csv")
        dosya.rename(hedef)


def oku(dosya=None):
    dosya = Path(dosya or DEFTER)
    if not dosya.exists():
        return None
    df = pd.read_csv(dosya, dtype=str, encoding="utf-8-sig")
    return df if "kisa_sinyal" in df.columns else None


def puanla(kapanislar, dosya=None, sembol=None):
    """kapanislar: {sembol: pd.Series(kapanış, index=gün)}. Vadesi dolan kararların isabeti.
    Dönüş: {"kisa": {...}, "uzun": {...}} her biri {"n", "isabet", "ham_n", "ham_isabet", "bekleyen"}."""
    dosya = Path(dosya or DEFTER)
    bos = {hz: {"n": 0, "isabet": None, "ham_n": 0, "ham_isabet": None, "bekleyen": 0} for hz in VADE}
    df = oku(dosya)
    if df is None:
        return bos
    if sembol:
        df = df[df["sembol"] == sembol]
    sonuc = {hz: {"kar": [], "ham": [], "bekleyen": 0} for hz in VADE}
    for _, r in df.iterrows():
        c = kapanislar.get(r["sembol"])
        if c is None or not len(c):
            continue
        idx = pd.DatetimeIndex(c.index)
        idx = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
        c = pd.Series(c.to_numpy(float), index=idx)
        t = pd.Timestamp(r["veri_gunu"])
        if t not in c.index:
            continue
        i = c.index.get_loc(t)
        for hz, u in VADE.items():
            if i + u >= len(c):
                sonuc[hz]["bekleyen"] += 1
                continue
            g = c.iloc[i + u] / c.iloc[i] - 1
            for alan, liste in ((f"{hz}_sinyal", "kar"), (f"{hz}_ham", "ham")):
                s = r.get(alan)
                if s == "AL":
                    sonuc[hz][liste].append(g > 0)
                elif s == "SAT":
                    sonuc[hz][liste].append(g < 0)
    out = {}
    for hz, z in sonuc.items():
        out[hz] = {"n": len(z["kar"]), "isabet": float(np.mean(z["kar"])) if z["kar"] else None,
                   "ham_n": len(z["ham"]), "ham_isabet": float(np.mean(z["ham"])) if z["ham"] else None,
                   "bekleyen": z["bekleyen"]}
    return out


def karne_satiri(p, hz):
    z = p.get(hz) or {}
    if z.get("n"):
        return f"Canlı karne: son {z['n']} kararda %{z['isabet'] * 100:.0f} isabet."
    if z.get("ham_n"):
        return (f"Canlı karne: AL/SAT verilmedi. Kuralın ham görüşü {z['ham_n']} kez puanlandı, isabet "
                f"%{z['ham_isabet'] * 100:.0f}" + (" (henüz az veri)." if z["ham_n"] < 30 else "."))
    return "Canlı karne: henüz vadesi dolmuş karar yok."
