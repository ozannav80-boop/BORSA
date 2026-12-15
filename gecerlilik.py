"""Senaryo geçerliliği (PLAN.md 37, 1. adım).

Plan SON KAPANMIŞ mumla kurulur (enstruman.kapali_mumlar). Gün içinde fiyat planın zarar kesini / geçersizlik
seviyesini görür, TP1'e ulaşır ya da güncel fiyattan R/Ö eşiğin altına düşerse eski plan "aktif" gösterilmez:
durum GEÇERSİZ (güncellenmeli) olur. Tetik seviyesi gün içinde aşıldıysa ama gün kapanmadıysa durum BEKLEMEDE olur
(teyit gün sonu kapanışıyla). Veri bayatsa plan güncellenmeli sayılır.

Bu modül sinyal üretmez ve al/sat kuralını değiştirmez; yalnızca eski bir planın ekranda aktif görünmesini engeller
(her zaman daha temkinli yöne). Eşikler sabittir.
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

KALITE_ESIK = 1.5        # R/Ö bunun altında: düşük kalite / pas (BIST 50 tarayıcısıyla aynı eşik, PLAN.md 35)
BAYAT_GUN = 5            # son kapanış bundan eski (takvim günü): veri bayat, plan güncellenmeli (veri_kontrol ile aynı)

ALIM = ("simdi_al", "bekleme_emri", "kirilimda_al")
SATIS = ("aciga_satis",)


def _sayi(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if np.isfinite(x) else None


def rr(giris, stop, hedef, yon=1):
    """Risk/ödül = (hedef − giriş) / (giriş − stop), yöne göre. Geçersiz girdide None."""
    g, s, h = _sayi(giris), _sayi(stop), _sayi(hedef)
    if g is None or s is None or h is None:
        return None
    risk, odul = yon * (g - s), yon * (h - g)
    if risk <= 0 or odul <= 0:
        return None
    return odul / risk


def kalite(r):
    """R/Ö etiketi: None → 'yok', < KALITE_ESIK → 'dusuk' (pas), değilse 'yeterli'."""
    if r is None:
        return "yok"
    return "dusuk" if r < KALITE_ESIK else "yeterli"


def denetle(k, canli=None, plan_gunu=None, simdi=None, bayat_gun=BAYAT_GUN):
    """k: islem_plani.kart() çıktısı (durum, plan, tekrar_bak). canli: kesinleşmemiş günün satırı (High/Low/Close)
    ya da None. plan_gunu: planın kurulduğu kapanışın tarihi.
    Dönüş: {durum: 'aktif' | 'beklemede' | 'gecersiz', neden: str | None, guncel_rr: float | None}."""
    out = {"durum": "aktif", "neden": None, "guncel_rr": None}
    if plan_gunu is not None:
        simdi = simdi or datetime.now(timezone.utc)
        gun = pd.Timestamp(plan_gunu).date()
        bugun = (simdi.date() if simdi.tzinfo is None else simdi.astimezone(timezone.utc).date())
        if (bugun - gun).days > bayat_gun:
            return {"durum": "gecersiz", "neden": f"Veri bayat (son kapanış {gun:%d.%m.%Y}): plan güncellenmeli.",
                    "guncel_rr": None}
    p, du = (k or {}).get("plan"), (k or {}).get("durum")
    if canli is None:
        return out
    hi, lo, c = _sayi(canli.get("High")), _sayi(canli.get("Low")), _sayi(canli.get("Close"))
    if c is None:
        return out
    from ozet import _f
    if not p or du not in ALIM + SATIS:
        tb = _sayi((k or {}).get("tekrar_bak"))
        if tb is not None and (hi if hi is not None else c) > tb:
            return {"durum": "beklemede", "neden": f"Tekrar bakılacak seviye ({_f(tb)}) gün içinde aşıldı; plan gün sonu "
                                                   "kapanışıyla güncellenir.", "guncel_rr": None}
        return out
    yon = -1 if du in SATIS else 1
    stop, tp1, giris = _sayi(p.get("stop")), _sayi(p.get("tp1")), _sayi(p.get("giris"))
    asiri = lo if yon > 0 else hi          # zarar kes yönündeki uç
    hedef_uc = hi if yon > 0 else lo
    if stop is not None and asiri is not None and yon * (asiri - stop) <= 0:
        return {"durum": "gecersiz", "neden": f"Fiyat gün içinde zarar kes / geçersizlik seviyesini ({_f(stop)}) gördü: "
                                              "senaryo geçersiz, yeni kapanışla güncellenmeli.", "guncel_rr": None}
    if tp1 is not None and hedef_uc is not None and yon * (hedef_uc - tp1) >= 0:
        return {"durum": "gecersiz", "neden": f"Fiyat TP1'e ({_f(tp1)}) ulaştı: giriş fırsatı geçti, senaryo "
                                              "güncellenmeli.", "guncel_rr": None}
    g_rr = rr(c, stop, tp1, yon)
    out["guncel_rr"] = g_rr
    if du in ("simdi_al",) + SATIS and (g_rr is None or g_rr < KALITE_ESIK):
        return {"durum": "gecersiz", "neden": "Fiyat giriş bandından uzaklaştı: güncel fiyattan risk/ödül "
                                              + (f"1 : {_o(g_rr)}" if g_rr is not None else "hesaplanamıyor")
                                              + f" (eşik {_o(KALITE_ESIK)}). Kovalanmaz; plan güncellenmeli.",
                "guncel_rr": g_rr}
    if du == "kirilimda_al" and giris is not None and hi is not None and hi > giris:
        return {"durum": "beklemede", "neden": f"Fiyat gün içinde {_f(giris)} üstüne çıktı; kırılım gün sonu kapanışı ve "
                                               "hacimle teyit edilmeden işlem yok.", "guncel_rr": g_rr}
    if du == "bekleme_emri":
        bant = p.get("bant") or (None, None)
        b0, b1 = _sayi(bant[0]), _sayi(bant[1])
        if b0 is not None and b1 is not None and lo is not None and lo <= b1:
            return {"durum": "beklemede", "neden": f"Fiyat gün içinde bant içine ({_f(b0)} – {_f(b1)}) geldi; dönüş mumu "
                                                   "gün sonu kapanışıyla teyit edilmeden işlem yok.", "guncel_rr": g_rr}
    return out


def _o(x):
    return f"{x:.1f}".replace(".", ",")


def tarama_eski(tarama_veri_gunu, son_kapali_gun):
    """Oturumda saklanan tarama sonucu, şu anki son kapanmış günden eskiyse True (kartlar 'güncellenmeli')."""
    if tarama_veri_gunu is None or son_kapali_gun is None:
        return False
    return pd.Timestamp(tarama_veri_gunu).date() < pd.Timestamp(son_kapali_gun).date()
