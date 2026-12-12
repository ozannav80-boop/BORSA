"""Karar sekmesinin en üstündeki kanıt şeridi: bir hisse için panelin söylediklerinden HANGİSİ testte tuttu?

Ölçüm sonuçları (olcum/RAPOR_*.md) özetle:
  testte tuttu   : aylık hisseler arası sıralama (RAPOR_5, RAPOR_7), aşağı kırılım sonrası geri test ve başarısız yukarı
                   kırılım uyarıları (RAPOR_6, Aşama 6b)
  testte tutmadı : istatistik motorunun AL/SAT'ı (RAPOR_3), alım bölgesi planı (RAPOR_4), trader görünümü (RAPOR_8),
                   formasyonlar (RAPOR_9), büyük oyuncu izi ve dış etkenler (RAPOR_4)
Bu modül yalnızca bu sonuçları okur ve sıralar; kararı değiştirmez. Her satır: {ad, durum, renk, kanit, not}.
  renk : "poz" | "neg" | "ai" (nötr)
  kanit: "tuttu" | "tutmadi" | "olculmedi"
"""
import siralama as S
import trader as T

KANIT_AD = {"tuttu": "testte tuttu", "tutmadi": "testte tutmadı", "olculmedi": "ölçülmedi"}


def _tarih(t):
    try:
        y, a, g = str(t)[:10].split("-")
        return f"{g}.{a}.{y}"
    except ValueError:
        return str(t)


def siralama_satiri(sembol, kayit=None):
    if not sembol.upper().endswith(".IS"):
        return None
    kayit = kayit if kayit is not None else S.son_siralama_oku()
    if not kayit or not kayit.get("son"):
        return None
    liste = kayit["son"].get("liste") or []
    sira = next((i + 1 for i, x in enumerate(liste) if x["sembol"] == sembol), None)
    ilk = kayit.get("ilk_n", S.ILK_N)
    kanit = "tuttu" if kayit.get("gecti") else "tutmadi"
    if sira is None:
        return {"ad": "Aylık sıralama", "durum": "Bu hisse sıralama listesinde yok (liste BIST30 civarı büyük hisseler).",
                "renk": "ai", "kanit": kanit, "not": "Araçlar → Sıralama"}
    ust = sira <= ilk
    return {"ad": "Aylık sıralama",
            "durum": f"{len(liste)} hisse içinde {sira}." + (f" · ilk {ilk}'te" if ust else f" · ilk {ilk}'te değil"),
            "renk": "poz" if ust and kanit == "tuttu" else "ai", "kanit": kanit,
            "not": f"{_tarih(kayit['son']['tarih'])} kapanışına göre; portföy ay sonunda değişir. Liste: Araçlar → Sıralama"}


def uyari_satiri(d, ist=None, gun=5):
    """Son `gun` günde görülen KANITLI trader uyarıları (tuzak/geri test)."""
    ist = ist if ist is not None else T.istatistik_oku()
    kanitli = [k for k in T.YENI_OLAYLAR if (ist.get(k) or {}).get("kanitli")]
    if not kanitli:
        return None
    so = [x for x in T.son_olaylar(d, ist, gun=gun) if x["anahtar"] in kanitli]
    if not so:
        return {"ad": "Zayıflık uyarıları", "durum": f"Son {gun} işlem gününde kanıtlı uyarı yok.", "renk": "ai", "kanit": "tuttu",
                "not": "Aşağı kırılım sonrası geri test ve başarısız yukarı kırılım izlenir."}
    return {"ad": "Zayıflık uyarısı", "durum": " ".join(x["metin"] for x in so), "renk": "neg", "kanit": "tuttu",
            "not": ("Geçmişte bu olaylardan sonraki 10 günde hisse endeksin gerisinde kaldı; yeni alım için uyarıdır, satış sinyali "
                    "değildir. Sıralamadan elde tutulan hissede bu uyarıyla erken satmak testte getiriyi düşürdü (RAPOR_12)."
                    + ((" " + T.rejim_ozeti()["uyari"]) if T.rejim_ozeti().get("uyari") else ""))}


def motor_satiri(mk):
    if not mk:
        return None
    k, u = mk["kisa"], mk["uzun"]
    guv = k.get("guvenilir") or u.get("guvenilir")
    return {"ad": "İstatistik motoru", "durum": f"Kısa vade {k['sinyal']} · uzun vade {u['sinyal']}",
            "renk": "poz" if guv and "AL" in (k["sinyal"], u["sinyal"]) else "neg" if guv and "SAT" in (k["sinyal"], u["sinyal"]) else "ai",
            "kanit": "tuttu" if guv else "tutmadi",
            "not": "Ayrıntı sayfanın altında." if guv else "Testlerde kazanç kanıtlanamadığı için AL/SAT vermiyor."}


def tarif_satiri(plan_kosullu):
    return {"ad": "Grafik okuması ve plan", "durum": "Alım bölgesi, zarar kes, formasyonlar, trader görünümü",
            "renk": "ai", "kanit": "tutmadi",
            "not": ("Yön tahmini olarak testte tutmadı; seviyeler aşağıda, kapalı bölümlerde." if plan_kosullu else
                    "Kural tek başına tutmadı, ama motor bu hissede alım yönünde; plan sayıları aşağıda açık.")}


def kanit_seridi(sembol, d, mk=None, plan_kosullu=True, kayit=None, ist=None):
    """Kanıt şeridinin satırları, önem sırasıyla (önce testte tutanlar)."""
    satir = [siralama_satiri(sembol, kayit), uyari_satiri(d, ist), motor_satiri(mk), tarif_satiri(plan_kosullu)]
    satir = [s for s in satir if s]
    sira = {"tuttu": 0, "tutmadi": 1, "olculmedi": 2}
    return sorted(satir, key=lambda s: sira[s["kanit"]])
