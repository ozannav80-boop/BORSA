"""VİOP (vadeli) teminat ve kaldıraç uyarısı. Bilgi amaçlıdır; işlem açmaz.

Başlangıç teminatı = sözleşme değeri × teminat oranı; sürdürme teminatı = başlangıç teminatının %75'i.
Hesap değeri (teminat + gerçekleşmemiş kâr/zarar) sürdürme teminatının altına inerse teminat tamamlama çağrısı gelir.
"""

SURDURME_ORAN = 0.75


def viop_durumu(sozlesme_sayisi, carpan, fiyat, giris, teminat_orani, hesap_teminat, yon=1):
    """Dönüş: {sozlesme_degeri, baslangic, surdurme, hesap_degeri, kaldirac, surdurme_uzaklik (oran),
    cagri_fiyati, uyari}."""
    deger = abs(sozlesme_sayisi) * carpan * fiyat
    bas = abs(sozlesme_sayisi) * carpan * giris * teminat_orani
    sur = SURDURME_ORAN * bas
    kz = yon * (fiyat - giris) * abs(sozlesme_sayisi) * carpan
    hesap = hesap_teminat + kz
    kaldirac = deger / hesap if hesap > 0 else float("inf")
    pay = (hesap - sur) / hesap if hesap > 0 else -1.0
    # fiyat nereye giderse hesap sürdürmeye iner: hesap_teminat + yon*(p−giris)*n*c = sur
    n_c = abs(sozlesme_sayisi) * carpan
    cagri = giris + (sur - hesap_teminat) / (yon * n_c) if n_c else None
    if hesap <= sur:
        uyari = "TEMİNAT TAMAMLAMA: hesap değeri sürdürme teminatının altında"
    elif pay < 0.10:
        uyari = "Sürdürme teminatına çok yakın (%10'dan az pay)"
    elif kaldirac > 5:
        uyari = f"Kaldıraç yüksek ({kaldirac:.1f}×)".replace(".", ",")
    else:
        uyari = None
    return {"sozlesme_degeri": deger, "baslangic": bas, "surdurme": sur, "hesap_degeri": hesap, "kaldirac": kaldirac,
            "surdurme_uzaklik": pay, "cagri_fiyati": cagri, "uyari": uyari}


# ---------------------------------------------------------------- VİOP sözleşme sayısı (PLAN.md 37, 1. adım)
from decimal import ROUND_DOWN, Decimal  # noqa: E402

VIOP_KOMISYON = Decimal("0.0003")    # varsayım: tek yön sözleşme değerinin %0,03'ü (aracı kuruma göre değişir)
TEMINAT_KULLANIM = Decimal("0.5")    # sermayenin en fazla yarısı teminata bağlanır (eski VİOP ekranıyla aynı)
VIOP_RR_ESIK = Decimal("1.5")        # masraf sonrası R/Ö bunun altında: düşük kalite / pas


def _d(x):
    if x is None:
        return None
    d = x if isinstance(x, Decimal) else Decimal(str(x))
    return d if d.is_finite() else None


def viop_risk_hesabi(sermaye, giris, stop, hedef=None, hedef2=None, yon=1, carpan=100, teminat_orani="0.15",
                     risk="0.01", fark="1", komisyon=VIOP_KOMISYON, teminat_kullanim=TEMINAT_KULLANIM, yari=False,
                     giris_ust=None, gec_fark=None):
    """Kaç sözleşme? Seviyeler SPOT fiyattır; fark = teorik vadeli / spot (vadeli karşılığı için çarpan).
    Sözleşme başı kayıp = |giriş − zarar kes| × fark × çarpan + iki yön komisyon. Sözleşme = aşağı yuvarla(risk bütçesi /
    sözleşme başı kayıp), teminat sınırıyla (sermaye × teminat_kullanim / bir sözleşme teminatı) kırpılır.
    Dönüş (Decimal): engel, sozlesme, risk_butce, birim_kayip, teminat_bir, teminat, kasa_riski (oran), stop_kayip,
    hedef_kazanc, rr_net, hedef2_kazanc, rr2_net, rr_ort, kaldirac, kalite, notlar[], uyarilar[].
    yari: yarısı ilk, yarısı ikinci hedefte satılır (Teknik'in planı); kalite iki satışın ortalamasıyla ölçülür.
    giris_ust: izin verilen en geç giriş; sözleşme sayısı ve kayıp buna göredir (Teknik'teki lot gibi). gec_fark: planın son günündeki vadeli / spot;
    vade farkı eridiği için kayıp büyür, kazanç küçülür, sayı kötü duruma göre çıkar. İkisi de verilmezse hesap eskisi gibidir.
    out["tek"]: BİR sözleşmenin sayıları (kayip = kötü durum, kayip_hizli, k1, k2, k1_gec, k2_gec, teminat); engel olsa da dolar."""
    S, g, s, h, h2 = _d(sermaye), _d(giris), _d(stop), _d(hedef), _d(hedef2)
    f, c, tm, r, k = _d(fark) or Decimal(1), _d(carpan), _d(teminat_orani), _d(risk), _d(komisyon) or Decimal(0)
    out = {"engel": None, "sozlesme": 0, "risk_butce": Decimal(0), "birim_kayip": None, "teminat_bir": None,
           "teminat": Decimal(0), "kasa_riski": Decimal(0), "stop_kayip": Decimal(0), "hedef_kazanc": None, "rr_net": None,
           "hedef2_kazanc": None, "rr2_net": None, "rr_ort": None, "kaldirac": None, "kalite": "yok", "notlar": [], "uyarilar": [], "tek": None}

    def engel(n):
        out["engel"] = n
        return out

    if not S or S <= 0:
        return engel("Sermaye girilmedi")
    if not g or not s or g <= 0 or s <= 0 or not c or c <= 0 or not tm or tm <= 0 or not r or r <= 0:
        return engel("Giriş, zarar kes, çarpan, teminat ve risk girilmeli")
    if yon * (g - s) <= 0:
        return engel("Zarar kes " + ("girişin altında" if yon > 0 else "girişin üstünde") + " olmalı")
    masraf = 2 * k * g * f * c
    u, gf = _d(giris_ust) or g, _d(gec_fark) or f
    bk_plan = abs(g - s) * f * c + masraf                                  # kalite planın kendi girişiyle ölçülür (Teknik'teki gibi)
    bk_hizli = yon * (u - s) * f * c + 2 * k * u * f * c
    bk = max(bk_hizli, yon * (u * f - s * gf) * c + 2 * k * u * f * c)
    butce = S * r
    n = int((butce / bk).to_integral_value(rounding=ROUND_DOWN))
    tb = u * f * c * tm
    out["tek"] = {"kayip": bk, "kayip_hizli": bk_hizli, "teminat": tb, "masraf": masraf,
                  **{a: (yon * (hh * q - g * f) * c - masraf if hh is not None else None) for a, hh, q in (("k1", h, f), ("k2", h2, f), ("k1_gec", h, gf), ("k2_gec", h2, gf))}}
    maks = int((S * (_d(teminat_kullanim) or Decimal(1)) / tb).to_integral_value(rounding=ROUND_DOWN))
    if n > maks:
        n = maks
        out["notlar"].append("Teminat sınırına takıldı (sermayenin en fazla yarısı teminata bağlanır); gerçek risk daha düşük")
    out.update(risk_butce=butce, birim_kayip=bk, teminat_bir=tb)
    if n <= 0:
        return engel("Bu risk bütçesiyle 1 sözleşme bile fazla: zarar kes uzak ya da sermaye küçük")
    out.update(sozlesme=n, teminat=tb * n, stop_kayip=bk * n, kasa_riski=bk * n / S, kaldirac=u * f * c * n / S)
    for ad, hh in (("", h), ("2", h2)):
        if hh is not None and yon * (hh - g) > 0:
            kaz = (yon * (hh - g) * f * c - masraf) * n
            out[f"hedef{ad}_kazanc"] = kaz
            out[f"rr{ad}_net"] = kaz / (bk_plan * n)
    if yari and out["rr_net"] is not None and out["rr2_net"] is not None:
        out["rr_ort"] = (out["rr_net"] + out["rr2_net"]) / 2
    ro = out["rr_net"] if out["rr_ort"] is None else out["rr_ort"]
    if ro is not None:
        out["kalite"] = "dusuk" if ro < VIOP_RR_ESIK else "yeterli"
        if out["kalite"] == "dusuk":
            out["uyarilar"].append("Düşük kalite: masraf sonrası R/Ö 1,5'in altında. Pas.")
    if out["kaldirac"] > 5:
        out["uyarilar"].append(f"Kaldıraç yüksek ({out['kaldirac']:.1f}×)".replace(".", ","))
    return out
