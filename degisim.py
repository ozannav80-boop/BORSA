"""Ay sonu değişim planı ve takip (DEVAM.md yapılacaklar 2–3).

Değişim planı: aylık sıralamanın ilk 5'i (siralama.json) için sermaye girilir; hangi hisseden kaç adet satılıp
alınacağı ve masraf hesaplanır. Kural testteki gibidir (olcum/siralama_testi.portfoy): listede kalan hisseye
dokunulmaz, yalnızca listeden çıkan satılır ve boşalan yerlere eşit para ile yeni girenler alınır; ilk kurulumda
para beşe eşit bölünür. İstenirse (esitle=True) hepsi eşit ağırlığa getirilir (daha çok işlem, daha çok masraf).

Takip: kullanıcının gerçekte yaptığı işlemler (takip.csv) → bugünkü değer, kâr/zarar ve aynı parayı aynı günlerde
XU100'e yatırsaydı ne olurdu kıyası; kuralın seçtikleriyle karşılaştırma.

Hesap aracıdır, yatırım tavsiyesi değildir.
"""
import math
from pathlib import Path

import pandas as pd

from risk.gunluk import _gun, _sayi

TEK_YON = 0.0015            # komisyon %0,10 + kayma %0,05 (olcum/evren.py ile aynı varsayım)
TAKIP = Path(__file__).with_name("takip.csv")
TAKIP_KOLON = ["tarih", "sembol", "islem", "adet", "fiyat", "masraf"]


def _adet_al(para, fiyat, tek_yon):
    """`para` ile masraf dahil alınabilecek tam adet."""
    if fiyat <= 0 or para <= 0:
        return 0
    return int(math.floor(para / (fiyat * (1 + tek_yon)) + 1e-9))


def degisim_plani(nakit, hedef, fiyatlar, mevcut=None, tek_yon=TEK_YON, esitle=False):
    """nakit: elde (ya da eklenecek) TL. hedef: bu ayın listesi (sembol sırası). fiyatlar: {sembol: son fiyat}.
    mevcut: {sembol: adet} şu an elde olanlar. Dönüş: {satirlar, alis, satis, masraf, kalan_nakit, toplam, sonra}.
    satirlar: [{sembol, islem (Sat/Al/Tut), adet, fiyat, tutar, masraf, sonra_adet, sonra_deger}] (önce satışlar)."""
    mevcut = {s: int(a) for s, a in (mevcut or {}).items() if a and int(a) > 0}
    hedef = list(dict.fromkeys(hedef))
    eksik = [s for s in set(hedef) | set(mevcut) if not fiyatlar.get(s) or fiyatlar[s] <= 0]
    if eksik:
        raise ValueError("Fiyatı olmayan sembol: " + ", ".join(sorted(eksik)))
    nakit = float(nakit or 0)
    deger = {s: a * fiyatlar[s] for s, a in mevcut.items()}
    toplam = nakit + sum(deger.values())
    satirlar, sonra = [], dict(mevcut)
    para = nakit

    def sat(s, adet):
        nonlocal para
        tutar = adet * fiyatlar[s]
        m = tutar * tek_yon
        para += tutar - m
        sonra[s] = sonra.get(s, 0) - adet
        satirlar.append({"sembol": s, "islem": "Sat", "adet": adet, "fiyat": fiyatlar[s], "tutar": tutar, "masraf": m})

    # 1) listeden çıkanların hepsi satılır
    for s in sorted(mevcut):
        if s not in hedef:
            sat(s, mevcut[s])
    if not hedef:
        alim = {}
    elif esitle:
        # 2a) hepsi eşit ağırlığa: hedefin üstündekiler fazlası kadar satılır, sonra eksikler alınır
        pay = toplam / len(hedef)
        for s in hedef:
            fazla = sonra.get(s, 0) - int(pay // fiyatlar[s])
            if fazla > 0:
                sat(s, fazla)
        alim = {s: pay - sonra.get(s, 0) * fiyatlar[s] for s in hedef}
    else:
        # 2b) testteki kural: kalanlara dokunma, boşalan yerlere eşit para
        yeni = [s for s in hedef if sonra.get(s, 0) <= 0]
        alim = {s: para / len(yeni) for s in yeni} if yeni else {}
    alis_satir = []
    for s in hedef:
        p_ = alim.get(s, 0)
        adet = _adet_al(min(p_, para), fiyatlar[s], tek_yon) if p_ > 0 else 0
        if adet > 0:
            tutar = adet * fiyatlar[s]
            m = tutar * tek_yon
            para -= tutar + m
            sonra[s] = sonra.get(s, 0) + adet
            alis_satir.append({"sembol": s, "islem": "Al", "adet": adet, "fiyat": fiyatlar[s], "tutar": tutar, "masraf": m})
    # artan para (yuvarlama) sıradaki hisselere birer adet olarak dağıtılır, nakit eksiye düşmez
    degisti = True
    while degisti and alis_satir:
        degisti = False
        for r in sorted(alis_satir, key=lambda r: sonra[r["sembol"]] * r["fiyat"]):
            ek = r["fiyat"] * (1 + tek_yon)
            if para >= ek:
                para -= ek
                r["adet"] += 1
                r["tutar"] += r["fiyat"]
                r["masraf"] += r["fiyat"] * tek_yon
                sonra[r["sembol"]] += 1
                degisti = True
    satirlar += alis_satir
    for s in hedef:
        if sonra.get(s, 0) > 0 and not any(r["sembol"] == s for r in satirlar):
            satirlar.append({"sembol": s, "islem": "Tut", "adet": 0, "fiyat": fiyatlar[s], "tutar": 0.0, "masraf": 0.0})
    for r in satirlar:
        r["sonra_adet"] = max(sonra.get(r["sembol"], 0), 0)
        r["sonra_deger"] = r["sonra_adet"] * r["fiyat"]
    sonra = {s: a for s, a in sonra.items() if a > 0}
    return {"satirlar": satirlar, "alis": sum(r["tutar"] for r in satirlar if r["islem"] == "Al"),
            "satis": sum(r["tutar"] for r in satirlar if r["islem"] == "Sat"),
            "masraf": sum(r["masraf"] for r in satirlar), "kalan_nakit": para, "toplam": toplam, "sonra": sonra}


# ---------------------- takip ----------------------
def takip_oku(dosya=None):
    """Takip kayıtları → DataFrame (TAKIP_KOLON). dosya verilmezse kişisel kayıt deposu (kayitlar.py: bilgisayarda
    takip.csv, sitede kullanıcının kendi kayıtları; girişsiz kayitlar.GirisGerekli). Yoksa boş."""
    if dosya is None:
        import io

        import kayitlar as K
        tampon = io.StringIO()
        K.oku("takip").to_csv(tampon, index=False)
        tampon.seek(0)
        dosya = tampon
    try:
        df = pd.read_csv(dosya, dtype={"sembol": str, "islem": str}, encoding="utf-8-sig")
    except FileNotFoundError:
        return pd.DataFrame(columns=TAKIP_KOLON)
    for k in TAKIP_KOLON:
        if k not in df:
            df[k] = None
    return df[TAKIP_KOLON]


def takip_temizle(df):
    """Geçerli satırlar: tarih, sembol, islem Al/Sat, adet > 0, fiyat > 0. Sembol büyük harf, BIST için .IS eklenir."""
    df = df.copy()
    df["tarih"] = pd.to_datetime(df["tarih"].map(_gun), errors="coerce").dt.normalize()      # 05.12.2026 = 5 Aralık
    df["sembol"] = df["sembol"].astype(str).str.strip().str.upper()
    df.loc[~df["sembol"].str.contains(r"\.|\^|=|-", regex=True), "sembol"] += ".IS"
    df["islem"] = df["islem"].astype(str).str.strip().str.capitalize()
    for k in ("adet", "fiyat", "masraf"):
        df[k] = df[k].map(_sayi).astype(float)                                                # "10,5" okunmayınca satır siliniyordu
    ok = df["tarih"].notna() & df["islem"].isin(["Al", "Sat"]) & (df["adet"] > 0) & (df["fiyat"] > 0) & (df["sembol"] != "NAN.IS")
    df = df[ok].copy()
    df["masraf"] = df["masraf"].where(df["masraf"].notna(), df["adet"] * df["fiyat"] * TEK_YON)
    return df.sort_values("tarih").reset_index(drop=True)


def takip_yaz(df, dosya=None):
    """Temiz satırları yazar (dosya verilmezse kişisel kayıt deposuna; hata: kayitlar.KayitHatasi). Dönüş: satır sayısı."""
    out = takip_temizle(df)
    out["tarih"] = out["tarih"].dt.strftime("%Y-%m-%d")
    if dosya is None:
        import kayitlar as K
        K.yaz("takip", out)
    else:
        out.to_csv(dosya, index=False, encoding="utf-8-sig")
    return len(out)


def eldekiler(islemler):
    """Temiz işlemlerden net adet: {sembol: adet} (sıfırlananlar hariç)."""
    if islemler is None or not len(islemler):
        return {}
    isaret = islemler["islem"].map({"Al": 1, "Sat": -1})
    net = (islemler["adet"] * isaret).groupby(islemler["sembol"]).sum()
    return {s: int(a) for s, a in net.items() if a > 0}


def _gun_fiyati(seri, t):
    s = seri.dropna()
    s = s[s.index <= t]
    return float(s.iloc[-1]) if len(s) else None


def takip_ozeti(islemler, fiyatlar, endeks):
    """islemler: takip_temizle çıktısı. fiyatlar: {sembol: son fiyat}. endeks: XU100 kapanış serisi (tarih index).
    Kâr/zarar = satışlardan giren + eldekilerin bugünkü değeri − alışlara çıkan − masraflar.
    Endeks kıyası: her alışta aynı TL ile o günün kapanışından XU100 alınmış, her satışta aynı TL çekilmiş sayılır.
    Dönüş: dict ya da None (işlem yoksa)."""
    if islemler is None or not len(islemler):
        return None
    giden = float((islemler.loc[islemler.islem == "Al", "adet"] * islemler.loc[islemler.islem == "Al", "fiyat"]).sum())
    gelen = float((islemler.loc[islemler.islem == "Sat", "adet"] * islemler.loc[islemler.islem == "Sat", "fiyat"]).sum())
    masraf = float(islemler["masraf"].sum())
    elde = eldekiler(islemler)
    eksik = [s for s in elde if not fiyatlar.get(s)]
    deger = sum(a * fiyatlar[s] for s, a in elde.items() if fiyatlar.get(s))
    kz = gelen + deger - giden - masraf
    xu = None
    if endeks is not None and len(endeks):
        birim, ok = 0.0, True
        for _, r in islemler.iterrows():
            e = _gun_fiyati(endeks, r["tarih"])
            if not e:
                ok = False
                break
            tutar = r["adet"] * r["fiyat"]
            birim += (tutar if r["islem"] == "Al" else -tutar) / e
        if ok:
            xu_deger = birim * float(endeks.dropna().iloc[-1])
            xu = {"kz": xu_deger + gelen - giden, "deger": xu_deger}
    return {"giden": giden, "gelen": gelen, "masraf": masraf, "deger": deger, "kz": kz,
            "kz_yuzde": kz / giden if giden > 0 else None, "elde": elde, "eksik_fiyat": eksik,
            "xu_kz": xu["kz"] if xu else None, "fark": (kz - xu["kz"]) if xu else None,
            "fark_yuzde": ((kz - xu["kz"]) / giden) if xu and giden > 0 else None}


def kural_kiyasi(elde, kural_listesi):
    """Eldekiler ile kuralın bu ayki listesi: {uyan, eksik (kural var sende yok), fazla (sende var kural yok)}."""
    k, e = list(kural_listesi), set(elde)
    return {"uyan": [s for s in k if s in e], "eksik": [s for s in k if s not in e], "fazla": sorted(e - set(k))}


def gecerli_liste(bugun, kayit=None, defter=None):
    """Bugün uygulanacak liste. Ayın son iş günü kapanışıyla deftere yazılan liste, ertesi ay boyunca kesindir
    (testteki kural: ay sonu seçilir, bir ay tutulur). Bu ayın defter kaydı yoksa siralama.json'daki son liste
    önizlemedir: kesinleşmesi için ay sonu kapanışı beklenir.
    kayit: siralama.json içeriği. defter: siralama_defteri.csv DataFrame'i (veri_gunu, sira, sembol, fiyat).
    Dönüş: {liste, tarih, kesin, degisim} (degisim: sonraki değişim günü) ya da None."""
    bugun = pd.Timestamp(bugun).normalize()
    ay_sonu = (bugun + pd.offsets.BMonthEnd(0)).normalize()
    onceki_ay_sonu = (bugun - pd.offsets.BMonthEnd(1)).normalize()
    if defter is not None and len(defter):
        d = defter.copy()
        d["t"] = pd.to_datetime(d["veri_gunu"]).dt.normalize()
        d = d[d["t"] <= bugun]
        if len(d):
            t = d["t"].max()
            # son kayıt bir önceki ay sonu ya da bugün olmalı; daha eskiyse artık geçerli değil
            if t >= onceki_ay_sonu - pd.Timedelta(days=4):
                g = d[d["t"] == t].sort_values("sira")
                return {"liste": list(g["sembol"]), "tarih": t, "kesin": True,
                        "degisim": (t + pd.offsets.BMonthEnd(1)).normalize()}
    son = (kayit or {}).get("son") or {}
    liste = [x["sembol"] for x in son.get("liste") or []][: (kayit or {}).get("ilk_n", 5)]
    if not liste:
        return None
    return {"liste": liste, "tarih": pd.Timestamp(son["tarih"]), "kesin": False, "degisim": ay_sonu}
