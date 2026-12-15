"""R cinsinden işlem günlüğü. Panelin mevcut günlüğünü okur: islem_gunlugu.csv (proje kökü; kişisel veri, git'e girmez;
Araçlar → Diğer → İşlem günlüğü ekranında doldurulur).

Panel kolonları (tarih, sembol, yon long/short, giris, stop, hedef, adet, cikis_tarihi, cikis, hata_etiketi, not)
burada şu ortak biçime çevrilir: tarih, sembol, yon (1 al / −1 sat), giris, stop, cikis, lot, cikis_tarih, not.
R = (çıkış − giriş) × yön / |giriş − stop|. Açık işlemde çıkış boştur.
30 işlemden önce "sonuç anlamlı değil" uyarısı verilir.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.istatistik import en_uzun_kayip_serisi
from risk.boyut import yarim_kelly

DOSYA = Path(__file__).resolve().parent.parent / "islem_gunlugu.csv"
KOLON = ["tarih", "sembol", "yon", "giris", "stop", "cikis", "lot", "cikis_tarih", "not"]
ANLAMLI_N = 30


def oku(dosya=None):
    """dosya verilirse o CSV; verilmezse kişisel kayıt deposu (kayitlar.py: bilgisayarda islem_gunlugu.csv, sitede
    kullanıcının kendi veritabanı kayıtları). Sitede giriş yoksa boş tablo. Okunamazsa kayitlar.KayitHatasi."""
    if dosya is None:
        import io

        import kayitlar as K
        try:
            ham = K.oku("islem_gunlugu")
        except K.GirisGerekli:
            return pd.DataFrame(columns=KOLON)
        tampon = io.StringIO()
        ham.to_csv(tampon, index=False)
        tampon.seek(0)
        df = pd.read_csv(tampon)
    else:
        if not Path(dosya).exists():
            return pd.DataFrame(columns=KOLON)
        df = pd.read_csv(dosya, encoding="utf-8-sig")
    df = df.rename(columns={"adet": "lot", "cikis_tarihi": "cikis_tarih"})
    if "yon" in df:
        df["yon"] = df["yon"].map(lambda v: -1 if str(v).strip().lower() in ("short", "-1", "sat") else 1)
    for k in KOLON:
        if k not in df:
            df[k] = np.nan
    return df[KOLON]


def oku_ekran():
    """Ekranlar için: (günlük, uyarı ya da None). Okunamazsa boş günlük ve uyarı; risk sınırları o zaman eksik kalır."""
    import kayitlar as K
    try:
        return oku(), (None if K.yetkili() else "İşlem günlüğün için giriş yapmadın; açık işlemler hesaba katılmadı.")
    except K.KayitHatasi as ex:
        return pd.DataFrame(columns=KOLON), f"İşlem günlüğü okunamadı ({ex}); açık işlemler hesaba katılmadı."


def r_carpani(df):
    yon = pd.to_numeric(df["yon"], errors="coerce").fillna(1)
    g, s, c = (pd.to_numeric(df[k], errors="coerce") for k in ("giris", "stop", "cikis"))
    risk = (g - s).abs().replace(0, np.nan)
    return (c - g) * yon / risk


def karne(df):
    """Kapanmış işlemler üzerinden: n, isabet, beklenti R, ortalama kazanç/kayıp R, en uzun kayıp serisi, yarım Kelly
    (bilgi), uyarı."""
    r = r_carpani(df)
    kapali = df.assign(R=r)[r.notna()]
    if "cikis_tarih" in kapali:
        kapali = kapali.sort_values("cikis_tarih")
    R = kapali["R"].to_numpy(float)
    n = len(R)
    out = {"n": n, "acik": int(df["cikis"].isna().sum()) if len(df) else 0}
    if n == 0:
        out["uyari"] = "Henüz kapanmış işlem yok."
        return out
    kaz, kay = R[R > 0], R[R <= 0]
    out.update({"isabet": float((R > 0).mean()), "beklenti_R": float(R.mean()),
                "ort_kazanc_R": float(kaz.mean()) if len(kaz) else np.nan,
                "ort_kayip_R": float(kay.mean()) if len(kay) else np.nan,
                "kayip_serisi": en_uzun_kayip_serisi(R), "toplam_R": float(R.sum())})
    out["yarim_kelly"] = yarim_kelly(out["isabet"], out["ort_kazanc_R"], out["ort_kayip_R"])
    out["uyari"] = (f"{n} işlem var; {ANLAMLI_N} işlemden önce sonuç anlamlı değil (şans payı çok büyük)."
                    if n < ANLAMLI_N else None)
    return out


def sermaye_egrisi(df, baslangic):
    """Kapanmış işlemlerin TL kâr/zararıyla sermaye eğrisi → (güncel sermaye, zirve)."""
    r = df.copy()
    for k in ("giris", "cikis", "lot", "yon"):
        r[k] = pd.to_numeric(r[k], errors="coerce")
    r = r[r["cikis"].notna()]
    if "cikis_tarih" in r:
        r = r.sort_values("cikis_tarih")
    kz = ((r["cikis"] - r["giris"]) * r["yon"].fillna(1) * r["lot"].fillna(0)).to_numpy(float)
    egri = baslangic + np.concatenate([[0.0], np.cumsum(kz)])
    return float(egri[-1]), float(egri.max())
