"""Pozisyon boyutu ve portföy risk sınırları.

Pozisyon (lot) = (sermaye × işlem riski %) / (giriş − stop). Varsayılan risk %0,5, üst sınır %1.
Toplam açık risk (bütün açık pozisyonların stopa kadar kaybı) ≤ sermayenin %4'ü. Aynı sektörde en fazla 2 pozisyon.
Düşüş freni: sermaye zirvesinden %10 düşüşte işlem riski yarıya iner; %15'te yeni işlem yok.
Kesirli (yarım) Kelly yalnız BİLGİ amaçlı gösterilir; boyut için kullanılmaz.
"""
import math

from risk.sektor import sektor

VARSAYILAN_RISK = 0.005
UST_RISK = 0.01
TOPLAM_RISK = 0.04
SEKTOR_MAKS = 2
POZ_SINIR = 0.20                 # tek varlığa paranın en çok %20'si
FREN_YARI, FREN_DUR = 0.10, 0.15


def dusus_freni(sermaye, zirve):
    """Dönüş: (çarpan, durum, düşüş). çarpan 1 normal, 0,5 yarım risk, 0 yeni işlem yok."""
    if not zirve or zirve <= 0 or sermaye is None:
        return 1.0, "normal", 0.0
    d = max(0.0, 1 - sermaye / zirve)
    if d >= FREN_DUR:
        return 0.0, "dur", d
    if d >= FREN_YARI:
        return 0.5, "yarim", d
    return 1.0, "normal", d


def pozisyon(sermaye, giris, stop, risk=VARSAYILAN_RISK, zirve=None, acik=None, sembol=None):
    """Önerilen lot ve gerekçeler. acik: [{sembol, giris, stop, lot}] açık pozisyonlar.
    Dönüş: {lot, risk_orani, risk_tl, pozisyon_tl, engel (None ya da neden), notlar[]}."""
    notlar = []
    risk = min(max(float(risk), 0.0), UST_RISK)
    if risk != VARSAYILAN_RISK:
        notlar.append(f"İşlem riski %{risk * 100:.2f}".replace(".", ","))
    carpan, durum, d = dusus_freni(sermaye, zirve)
    if durum == "dur":
        return {"lot": 0, "risk_orani": 0.0, "risk_tl": 0.0, "pozisyon_tl": 0.0,
                "engel": f"Düşüş freni: sermaye zirveden %{d * 100:.1f} aşağıda (≥ %15) — yeni işlem yok".replace(".", ","),
                "notlar": notlar}
    if durum == "yarim":
        risk *= carpan
        notlar.append(f"Düşüş freni: zirveden %{d * 100:.1f} aşağıda, risk yarıya indi".replace(".", ","))
    if not (giris and stop) or giris <= stop:
        return {"lot": 0, "risk_orani": risk, "risk_tl": 0.0, "pozisyon_tl": 0.0, "engel": "Stop girişin altında olmalı",
                "notlar": notlar}
    acik = acik or []
    if sembol and sum(1 for p in acik if sektor(p["sembol"]) == sektor(sembol) and sektor(sembol) != "Diğer") >= SEKTOR_MAKS:
        return {"lot": 0, "risk_orani": risk, "risk_tl": 0.0, "pozisyon_tl": 0.0,
                "engel": f"Aynı sektörde ({sektor(sembol)}) zaten {SEKTOR_MAKS} pozisyon var", "notlar": notlar}
    mevcut = toplam_acik_risk(acik)
    kalan = max(0.0, TOPLAM_RISK * sermaye - mevcut)
    risk_tl = min(sermaye * risk, kalan)
    if risk_tl <= 0:
        return {"lot": 0, "risk_orani": risk, "risk_tl": 0.0, "pozisyon_tl": 0.0,
                "engel": "Toplam açık risk sınırı (%4) dolu", "notlar": notlar}
    if risk_tl < sermaye * risk:
        notlar.append("Toplam açık risk sınırına (%4) göre küçültüldü")
    lot = int(math.floor(risk_tl / (giris - stop)))
    if lot * giris > sermaye:
        lot = int(sermaye // giris)
        notlar.append("Pozisyon sermayeyi aşacağı için küçültüldü (kaldıraç yok)")
    return {"lot": lot, "risk_orani": risk, "risk_tl": lot * (giris - stop), "pozisyon_tl": lot * giris, "engel": None,
            "notlar": notlar}


def _var(v):
    return v is not None and math.isfinite(float(v)) and float(v) > 0


def tam_mi(z):
    """Açık işlemin giriş, stop ve adedi yazılmış mı? Yazılmamışsa riski hesaplanamaz."""
    return all(_var(z.get(k)) for k in ("giris", "stop", "lot"))


def acik_risk(z):
    """Açık işlemin stopa kadar kaybı. Stop girişin ötesine (kâra) çekildiyse ya da bilgi eksikse 0. yon: 1 alım, -1 açığa satış."""
    return max(0.0, (z["giris"] - z["stop"]) * (z.get("yon") or 1)) * z["lot"] if tam_mi(z) else 0.0


def toplam_acik_risk(acik):
    return float(sum(map(acik_risk, acik or [])))


def paraya_ayir(acik, para):
    """(bu para birimindeki açık işlemler, başka para birimindekilerin sayısı). Dolar riski TL toplamına girmez. Sembol tam yazılmış olmalı (gunluk.hesap)."""
    from kurum.pazar import PAZAR, bul
    bizim = [z for z in acik or [] if PAZAR[bul(z["sembol"])]["para"] == para]
    return bizim, len(acik or []) - len(bizim)


def sinirla(S, acik, sembol=None, fren=None, zirve=None):
    """Yeni işlemin sınırları, tek kaynak: Teknik'teki adet (kurum/pozisyon) ile Araçlar > Risk (risk_hesabi) aynı sayıları okur.
    acik: aynı para birimindeki açık işlemler (paraya_ayir). fren: gunluk.fren çıktısı. zirve: paranın en yüksek hâli.
    Dönüş: engel (None ya da neden), carpan (1 / 0,5 / 0), yari (yarıya inmenin nedenleri), risk, kalan (yeni işleme kalan risk payı), ayni (bu varlıktaki para), eksik."""
    acik = list(acik or [])
    sk = sektor(sembol) if sembol and str(sembol).upper().endswith(".IS") else "Diğer"      # yalnız BIST: aynı kısaltmalı yabancı hisse karışmasın
    n = sum(sektor(z["sembol"]) == sk for z in acik) if sk != "Diğer" else 0
    kayip, (carpan, dusus, d) = (fren or {}).get("durum"), dusus_freni(S, zirve)
    yz = f"%{d * 100:.1f}".replace(".", ",")
    engel = None
    if kayip == "dur":
        engel = "kayıp freni açık, bugün yeni işlem yok"
    elif dusus == "dur":
        engel = f"düşüş freni açık: paran en yüksek hâlinden {yz} aşağıda (sınır %15), yeni işlem yok"
    elif n >= SEKTOR_MAKS:
        engel = f"aynı sektörde ({sk}) zaten {n} açık işlemin var, sınır {SEKTOR_MAKS}"
    yari = (["kayıp freni riski yarıya indirdi"] if kayip == "yarim" else []) + ([f"düşüş freni riski yarıya indirdi (paran en yüksek hâlinden {yz} aşağıda)"] if dusus == "yarim" else [])
    risk = toplam_acik_risk(acik)
    ayni = sum(float(z["giris"]) * float(z["lot"]) for z in acik if sembol and str(z["sembol"]).upper() == str(sembol).upper() and _var(z.get("giris")) and _var(z.get("lot")))
    return {"engel": engel, "carpan": 0.0 if engel else .5 if yari else 1.0, "yari": yari, "risk": risk, "kalan": max(0.0, TOPLAM_RISK * S - risk), "ayni": ayni,
            "eksik": sum(not tam_mi(z) for z in acik), "dusus": dusus}


def yarim_kelly(isabet, ort_kazanc_R, ort_kayip_R):
    """Bilgi: yarım Kelly oranı (R cinsinden kazanç/kayıp ile). Kenar yoksa 0. Boyut için KULLANILMAZ."""
    if not (ort_kazanc_R and ort_kayip_R) or ort_kayip_R >= 0 or ort_kazanc_R <= 0:
        return 0.0
    b = ort_kazanc_R / abs(ort_kayip_R)
    f = isabet - (1 - isabet) / b
    return max(0.0, f / 2)


# ------------------------------------------------------------------ PLAN.md 36: risk hesabı (Decimal, maliyetli)
# Tahmin yapmaz; girilen fiyatların aritmetiğidir. Maliyet tarayıcı ve RAPOR_32 ile aynı: alış = (fiyat + 1 adım) ×
# (1 + komisyon), satış = max(fiyat − 1 adım, 1 adım) × (1 − komisyon). BIST dışı: adım/kayma yok, yalnız komisyon.
from decimal import ROUND_DOWN, Decimal  # noqa: E402

KOMISYON_D = Decimal("0.0015")
RISK_SECENEK = (Decimal("0.0025"), Decimal("0.005"), Decimal("0.01"))
TABAN = Decimal("0.10")          # BIST günlük alt sınır (kötü gün satırı)
YOGUN = Decimal("0.25")          # pozisyon sermayenin %25'inden büyükse uyarı
RR_UYARI = Decimal("1.5")        # masraf sonrası R/Ö bunun altındaysa uyarı
MASRAF_UYARI = Decimal("0.20")   # masraf hisse başı kaybın %20'sinden büyükse uyarı
YAKIN_ADIM = 2                   # zarar kes girişe 2 fiyat adımından yakınsa uyarı
KESIR = Decimal("0.000001")      # kripto lot hassasiyeti


def _dz(x):
    if x is None:
        return None
    d = x if isinstance(x, Decimal) else Decimal(str(x))
    return d if d.is_finite() else None


def _yz(x, h=1):
    return ("%" + f"{x * 100:.{h}f}").replace(".", ",")


def yz_ek(x, h=1):
    """Yüzde ve iyelik eki: %25'i, %22'si, %0,50'si (söylenen son sayıya göre)."""
    from tarayici import _sira_ek
    m = _yz(x, h)
    tam, _, kes = m[1:].partition(",")
    n = int(kes) if kes and int(kes) else int(tam)
    return m + "'" + _sira_ek(n).split("'", 1)[1]


def risk_hesabi(sermaye, giris, stop, hedef=None, risk=Decimal("0.005"), zirve=None, acik=None, sembol=None,
                bist=True, komisyon=KOMISYON_D, kesirli=False, hedef2=None, fren=None, poz_sinir=None, yari=False):
    """Kaç lot alınmalı? Dönüş (Decimal alanlar): engel (None ya da neden), lot, risk_orani, risk_butce, giris, stop,
    hedef (BIST'te fiyat adımına yuvarlanmış), alis_birim, satis_birim, birim_kayip, pozisyon_tl, sermaye_payi,
    stop_kayip, stop_oran, hedef_kazanc, rr_net, masraf_payi, taban_kayip, notlar[], uyarilar[].
    PLAN.md 37: hedef2 (TP2) verilirse hedef2_kazanc ve rr2_net; kalite = 'dusuk' (masraf sonrası R/Ö < 1,5: pas),
    'yeterli' ya da 'yok' (hedef yok).
    acik: aynı para birimindeki açık işlemler. fren: gunluk.fren çıktısı. poz_sinir: tek varlığa konabilecek pay (0.20); verilmezse sınır paranın tamamıdır.
    yari: Teknik'in planı gibi yarısı ilk, yarısı ikinci hedefte satılır; kalite iki satışın ortalamasıyla (rr_ort) ölçülür."""
    from tarayici import adima_yuvarla, fiyat_adimi
    S, g, s, h = _dz(sermaye), _dz(giris), _dz(stop), _dz(hedef)
    k = _dz(komisyon)
    r = min(max(_dz(risk) or Decimal(0), Decimal(0)), Decimal(str(UST_RISK)))
    out = {"engel": None, "lot": Decimal(0), "risk_orani": r, "risk_butce": Decimal(0), "giris": g, "stop": s, "hedef": h,
           "alis_birim": None, "satis_birim": None, "birim_kayip": None, "pozisyon_tl": Decimal(0),
           "sermaye_payi": Decimal(0), "stop_kayip": Decimal(0), "stop_oran": Decimal(0), "hedef_kazanc": None,
           "rr_net": None, "masraf_payi": None, "taban_kayip": None, "notlar": [], "uyarilar": [],
           "hedef2": _dz(hedef2), "hedef2_kazanc": None, "rr2_net": None, "rr_ort": None, "kalite": "yok"}
    notlar, uy = out["notlar"], out["uyarilar"]

    def engel(neden):
        out["engel"] = neden
        return out

    if not S or S <= 0:
        return engel("Sermaye girilmedi")
    if not g or not s or g <= 0 or s <= 0:
        return engel("Giriş ve zarar kes fiyatı girilmeli")
    if bist:
        g2, s2 = adima_yuvarla(g), adima_yuvarla(s)
        h2 = adima_yuvarla(h) if h else h
        if (g2, s2, h2) != (g, s, h):
            notlar.append("Fiyatlar Borsa İstanbul fiyat adımına yuvarlandı")
        g, s, h = g2, s2, h2
        out.update(giris=g, stop=s, hedef=h)
        if out["hedef2"]:
            out["hedef2"] = adima_yuvarla(out["hedef2"])
    if s >= g:
        return engel("Zarar kes, giriş fiyatından düşük olmalı")
    # frenler, sektör, toplam açık risk ve tek varlık sınırı: Teknik'teki adetle aynı kaynak
    buyuk = lambda m: m[0].upper() + m[1:]
    sn = sinirla(float(S), acik, sembol, fren, zirve)
    if sn["engel"]:
        return engel(buyuk(sn["engel"]))
    r = r * Decimal(str(sn["carpan"]))
    notlar += [buyuk(m) for m in sn["yari"]]
    if sn["eksik"]:
        uy.append(f"{sn['eksik']} açık işlemde giriş, stop ya da adet yazmıyor: riski hesaba katılamadı, gerçek riskin daha büyük.")
    out["risk_orani"] = r
    kalan = max(Decimal(str(TOPLAM_RISK)) * S - Decimal(str(sn["risk"])), Decimal(0))
    butce = min(S * r, kalan)
    if butce <= 0:
        return engel("Açık işlemlerin toplam riski sınırda (sermayenin %4'ü), yeni işlem yok")
    if butce < S * r:
        notlar.append("Açık işlemlerin toplam riski %4 sınırına yakın; bütçe küçültüldü")
    out["risk_butce"] = butce

    def alis(p):
        a = fiyat_adimi(p) if bist else Decimal(0)
        return (p + a) * (1 + k)

    def satis(p):
        a = fiyat_adimi(p) if bist else Decimal(0)
        return max(p - a, a) * (1 - k)

    al, sat = alis(g), satis(s)
    bk = al - sat
    out.update(alis_birim=al, satis_birim=sat, birim_kayip=bk)
    q = KESIR if kesirli else Decimal(1)
    lot = (butce / bk).quantize(q, rounding=ROUND_DOWN)
    if lot * al > S:
        lot = (S / al).quantize(q, rounding=ROUND_DOWN)
        notlar.append("Pozisyon sermayeyi aşacağı için küçültüldü (kaldıraç yok); gerçek risk daha düşük")
    if poz_sinir is not None:
        yer = max(Decimal(str(poz_sinir)) * S - Decimal(str(sn["ayni"])), Decimal(0))
        if lot * g > yer:
            lot = (yer / g).quantize(q, rounding=ROUND_DOWN)
            notlar.append(f"Tek varlığa paranın en çok {_yz(poz_sinir, 0)} kadarı konur; adet buna göre küçültüldü"
                          + (" (bu varlıkta zaten açık işlemin var)" if sn["ayni"] else ""))
            if lot <= 0:
                return engel(f"Bu varlıkta zaten açık işlemin var, tek yere en çok paranın {_yz(poz_sinir, 0)} kadarı konur" if sn["ayni"] else
                             f"Paranın {_yz(poz_sinir, 0)} kadarı 1 adet almaya yetmiyor")
    if lot <= 0:
        return engel("Bu risk bütçesiyle 1 lot bile fazla: zarar kes girişe göre çok uzak ya da sermaye küçük")
    out["lot"] = lot
    out["pozisyon_tl"] = lot * al
    out["sermaye_payi"] = lot * al / S
    out["stop_kayip"] = lot * bk
    out["stop_oran"] = lot * bk / S
    out["masraf_payi"] = (bk - (g - s)) / bk
    if h and h > g:
        out["hedef_kazanc"] = lot * (satis(h) - al)
        out["rr_net"] = out["hedef_kazanc"] / out["stop_kayip"]
    h2 = out["hedef2"]
    if h2 and h2 > g:
        out["hedef2_kazanc"] = lot * (satis(h2) - al)
        out["rr2_net"] = out["hedef2_kazanc"] / out["stop_kayip"]
        if yari and out["rr_net"] is not None:
            out["rr_ort"] = (out["rr_net"] + out["rr2_net"]) / 2
    ro = out["rr_net"] if out["rr_ort"] is None else out["rr_ort"]
    if ro is not None:
        out["kalite"] = "dusuk" if ro < RR_UYARI else "yeterli"
    if s > g * (1 - TABAN):
        out["taban_kayip"] = lot * (al - satis(g * (1 - TABAN)))
    # uyarılar (PLAN.md 36'daki sabit eşikler)
    if out["sermaye_payi"] > YOGUN:
        uy.append(f"Sermayenin {yz_ek(out['sermaye_payi'], 0)} tek hisseye gidiyor. Hisse zarar kesin altında açılırsa "
                  "kayıp planlanandan büyük olur.")
    if h is not None and h <= g:
        uy.append("Hedef, girişin üstünde değil.")
    elif ro is not None and ro < RR_UYARI:
        uy.append("Hedef riske göre küçük: masraf sonrası kazanç, zarar kesteki kaybın 1,5 katından az.")
    if out["masraf_payi"] > MASRAF_UYARI:
        uy.append(f"Masraf, zarar kesteki kaybın {yz_ek(out['masraf_payi'], 0)}: zarar kes girişe çok yakın.")
    if bist and g - s < YAKIN_ADIM * fiyat_adimi(s):
        uy.append("Zarar kes girişe 2 fiyat adımından yakın; küçük bir dalgalanmada çalışır.")
    return out
