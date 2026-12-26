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


def _sayi(v):
    """'10,5', '1.234,50', '10.5' ya da sayı → float; okunamazsa NaN. Günlük elle doldurulur, virgüllü yazılan fiyat kaybolmasın."""
    s = str(v).strip().replace(" ", "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    try:
        x = float(s)
    except ValueError:
        return np.nan
    return x if np.isfinite(x) else np.nan


def yon_oku(v):
    """Günlükteki yön → 1 (alım) ya da -1 (açığa satış). Boşsa alım."""
    return -1 if str(v).strip().replace("I", "ı").lower() in ("short", "açığa", "açığa satış", "kısa", "sat", "-1", "-1.0") else 1


def _gun(v):
    """Günlükteki tarih (GG.AA.YYYY ya da YYYY-AA-GG) → 'YYYY-AA-GG'. pandas kendi başına 05.12.2026'yı 12 Mayıs okur.
    Boş ya da okunamayan değer olduğu gibi kalır."""
    s = str(v).strip()
    if not s or s.lower() in ("nan", "none", "nat"):
        return np.nan
    t = pd.to_datetime(s, errors="coerce", dayfirst=not s[:4].isdigit())
    return v if pd.isna(t) else f"{t:%Y-%m-%d}"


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
        df["yon"] = df["yon"].map(yon_oku)
    for k in KOLON:
        if k not in df:
            df[k] = np.nan
    for k in ("giris", "stop", "cikis", "lot"):
        df[k] = df[k].map(_sayi).astype(float)
    df["cikis_tarih"] = df["cikis_tarih"].map(_gun)
    return df[KOLON]


def acik_islemler(df):
    """Günlükteki açık işlemler (çıkışı boş): [{sembol, yon, giris, stop, lot}]; yazılmamış fiyat ya da adet None. Sembolsüz satır atlanır."""
    if df is None or not len(df):
        return []
    dolu = lambda v: float(v) if pd.notna(v) and v > 0 else None
    return [dict(sembol=str(r.sembol).strip(), yon=int(r.yon), giris=dolu(r.giris), stop=dolu(r.stop), lot=dolu(r.lot))
            for r in df[df["cikis"].isna()].itertuples() if pd.notna(r.sembol) and str(r.sembol).strip()]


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


def hesap(df, coz=lambda s: s, bugun=None):
    """Ekranların okuduğu tek kişisel hesap: {acik, fren, kapanan, coz}. Semboller burada tam ada çevrilir ("THYAO" → "THYAO.IS"), para birimi ondan bulunur.
    kapanan: {"TL"/"dolar": {toplam, zirve (toplamın gördüğü en yüksek yer, en az 0), eksik (girişi ya da adedi yazılmamış, toplama girmeyen işlem), tarihsiz (çıkış tarihi olmayan, kayıp freninin sayamadığı işlem)}}."""
    from kurum.pazar import PAZAR, bul
    tam = lambda s: coz(str(s).strip()) or str(s).strip()
    kap = {}
    if df is not None and len(df):
        k = df[df["cikis"].notna() & df["sembol"].notna()]
        for para, q in k.groupby(k["sembol"].map(lambda s: PAZAR[bul(tam(s))]["para"])):
            son, zirve = sermaye_egrisi(q, 0.0)
            kap[para] = dict(toplam=son, zirve=zirve, eksik=int((q["giris"].isna() | q["lot"].isna()).sum()),
                             tarihsiz=int(pd.to_datetime(q["cikis_tarih"], errors="coerce").isna().sum()))
    return dict(acik=[{**z, "sembol": tam(z["sembol"])} for z in acik_islemler(df)], fren=fren(df, bugun), kapanan=kap, coz=coz)


def sermaye_egrisi(df, baslangic):
    """Kapanmış işlemlerin kâr/zararıyla sermaye eğrisi → (güncel sermaye, zirve). df tek para biriminde olmalı. Girişi ya da adedi yazılmamış işlem atlanır."""
    r = df.copy()
    for k in ("giris", "cikis", "lot", "yon"):
        r[k] = pd.to_numeric(r[k], errors="coerce")
    r = r[r["cikis"].notna()]
    if "cikis_tarih" in r:
        r = r.sort_values("cikis_tarih")
    kz = ((r["cikis"] - r["giris"]) * r["yon"].fillna(1) * r["lot"]).fillna(0).to_numpy(float)
    egri = baslangic + np.concatenate([[0.0], np.cumsum(kz)])
    return float(egri[-1]), float(egri.max())


# ---------------------------------------------------------------- kayıp freni (PLAN.md 39; ölçülmedi, yalnız korur)
ARDISIK_ZARAR = 3          # son kapanan işlemlerden üst üste bu kadar zarar → bugün yeni işlem yok
GUNLUK_R = -2.0            # bugün kapanan işlemlerin toplamı bu kadar R ya da daha kötü → bugün yeni işlem yok
KORUMA_KURAL = "Kural: günde −2R kayıpta ya da üst üste 3 zararda o gün yeni işlem yok; sonraki işlemde risk yarıya."


def koruma(df, bugun=None):
    """İşlem günlüğünün kapanmış işlemlerinden kayıp freni. df: oku() biçimi (boş / None olabilir). bugun: tarih (yoksa
    İstanbul'da bugün). Dönüş: {aktif, neden, ardisik, bugun_R, kural}. Okunamayan satırlar atlanır; hata vermez."""
    out = {"aktif": False, "neden": None, "ardisik": 0, "bugun_R": 0.0, "kural": KORUMA_KURAL}
    if df is None or not len(df):
        return out
    try:
        r = r_carpani(df)
        t = pd.to_datetime(df["cikis_tarih"], errors="coerce")
        k = pd.DataFrame({"R": r, "t": t}).dropna().sort_values("t", kind="stable")
    except (KeyError, TypeError, ValueError):
        return out
    if not len(k):
        return out
    n = 0
    for x in k["R"].to_numpy(float)[::-1]:
        if x < 0:
            n += 1
        else:
            break
    if bugun is None:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        bugun = datetime.now(ZoneInfo("Europe/Istanbul")).date()
    bugun = pd.Timestamp(bugun).normalize()
    tt = k["t"].dt.tz_localize(None) if getattr(k["t"].dt, "tz", None) is not None else k["t"]
    bR = float(k.loc[tt.dt.normalize() == bugun, "R"].sum())
    out.update(ardisik=n, bugun_R=bR)
    if bR <= GUNLUK_R:
        out.update(aktif=True, neden=f"Kayıp freni: bugün kapanan işlemler toplam {bR:+.1f}R (sınır {GUNLUK_R:.0f}R); "
                                     "bugün yeni işlem yok.".replace(".", ",", 1))
    elif n >= ARDISIK_ZARAR:
        out.update(aktif=True, neden=f"Kayıp freni: son {n} işlem üst üste zararla kapandı; bugün yeni işlem yok, sonraki "
                                     "işlemde risk yarıya.")
    return out


def fren(df, bugun=None):
    """Kayıp freninin aşaması, KORUMA_KURAL'ın sözüyle: {durum: "dur" | "yarim" | None, neden}.
    Son çıkış gününe bakılır: o gün −2R ya da daha kötüyse veya üst üste 3 zarar varsa o gün "dur", sonraki günlerde "yarim".
    Ardından kapanan bir işlem şartı bozunca fren kalkar. koruma() ayrı durur: o, son 3 işlem zararsa her gün "yeni işlem yok" der."""
    out = {"durum": None, "neden": None}
    if df is None or not len(df):
        return out
    k = pd.DataFrame({"R": r_carpani(df), "t": pd.to_datetime(df["cikis_tarih"], errors="coerce")}).dropna()
    if bugun is None:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        bugun = datetime.now(ZoneInfo("Europe/Istanbul")).date()
    bugun = pd.Timestamp(bugun).normalize()
    k = k.assign(t=k["t"].dt.normalize())
    k = k[k["t"] <= bugun].sort_values("t", kind="stable")
    if not len(k):
        return out
    son = k["t"].iloc[-1]
    gun_R = float(k.loc[k["t"] == son, "R"].sum())
    n = int((k["R"].to_numpy(float)[::-1] < 0).cumprod().sum())
    if gun_R > GUNLUK_R + 1e-9 and n < ARDISIK_ZARAR:
        return out
    neden = f"son {n} işlemin üst üste zararla kapandı" if n >= ARDISIK_ZARAR else \
        f"{'bugün' if son == bugun else f'{son:%d.%m.%Y} günü'} kapanan işlemlerin toplamı " + f"{gun_R:.1f}R".replace("-", "−").replace(".", ",")
    out.update(durum="dur" if son == bugun else "yarim", neden=neden)
    return out
