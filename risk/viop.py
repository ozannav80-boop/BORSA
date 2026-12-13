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
