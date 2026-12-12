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


SIRA_DOSYA = S.SONUC_DOSYA.with_name("sira.json")   # RAPOR_19: sıra grupları
ABD_DOSYA = S.SONUC_DOSYA.with_name("siralama_abd.json")   # RAPOR_21: aynı kural S&P 100'de
SAGLAM_DOSYA = S.SONUC_DOSYA.with_name("saglamlik.json")   # RAPOR_22: rastgele seçime karşı
SEKTOR_DOSYA = S.SONUC_DOSYA.with_name("sektor_rotasyon.json")   # RAPOR_23: ABD sektör ETF rotasyonu


def saglamlik_cumlesi(k=None):
    """RAPOR_22: sıralamanın ilk 5'i rastgele 5 hisseye göre. Yoksa ""."""
    k = k if k is not None else _json(SAGLAM_DOSYA)
    d = (k or {}).get("donem") or {}
    if not all(x in d for x in ("gelistirme", "dogrulama", "son_sinav")):
        return ""
    y = " / ".join(f"%{d[x]['yuzdelik'] * 100:.1f}".replace(".", ",") for x in ("gelistirme", "dogrulama", "son_sinav"))
    on = (f"Aynı hisselerden her ay rastgele 5 seçen {k.get('yol', 5000)} portföye karşı sıralamanın yüzdelik dilimi "
          f"{y} (2018–2023 / 2024–2025 / son 12 ay; RAPOR_22)")
    if k.get("gecti"):
        return on + ": başarı evrenden değil seçimden geliyor."
    return on + ": her dönemde belirgin ayrılmıyor."


def _yz(x):
    return f"%{x * 100:+.2f}".replace(".", ",")


def _json(dosya):
    try:
        import json
        from pathlib import Path
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def portfoy_ozeti(sembol, kayit=None, sira_kayit=None, abd_kayit=None):
    """Karar sekmesinin en üstü: bu ayın sıralama portföyü ve bakılan hissenin yeri (RAPOR_5, RAPOR_19).
    Dönüş: None (sıralama yok) ya da {tarih, degisim, ilk, liste_n, gecti, sira, grup, cumle, renk, grup_gecti, grup_zayif}.
    renk: "poz" (ilk grupta), "neg" (son grupta), "ai" (ortada / BIST dışı)."""
    import pandas as pd
    abd = not sembol.upper().endswith(".IS")
    if abd:
        abd_kayit = abd_kayit if abd_kayit is not None else _json(ABD_DOSYA)
        if abd_kayit and abd_kayit.get("gecti") and (abd_kayit.get("son") or {}).get("liste"):
            return _abd_ozeti(sembol, abd_kayit)
    kayit = kayit if kayit is not None else S.son_siralama_oku()
    if not kayit or not kayit.get("son") or not kayit["son"].get("liste"):
        return None
    sira_kayit = sira_kayit if sira_kayit is not None else _json(SIRA_DOSYA)
    liste = [x["sembol"] for x in kayit["son"]["liste"]]
    ilk_n = kayit.get("ilk_n", S.ILK_N)
    t = pd.Timestamp(kayit["son"]["tarih"])
    out = {"tarih": _tarih(kayit["son"]["tarih"]),
           "degisim": f"{(t + pd.offsets.BMonthEnd(0)).normalize():%d.%m.%Y}",
           "ilk": [s.replace(".IS", "") for s in liste[:ilk_n]], "liste_n": len(liste), "ilk_n": ilk_n,
           "gecti": bool(kayit.get("gecti")), "sira": None, "grup": None, "renk": "ai",
           "grup_gecti": bool(sira_kayit and sira_kayit.get("gecti")), "grup_zayif": bool(sira_kayit and sira_kayit.get("zayif"))}
    kod = sembol.replace(".IS", "")
    if abd:
        if abd_kayit and "gecti" in abd_kayit:
            sek = _json(SEKTOR_DOSYA) or {}
            ek = (" Sektör ETF rotasyonu da ölçüldü ve tutmadı (RAPOR_23)." if "gecti" in sek and not sek["gecti"] else "")
            out["cumle"] = (f"{kod} için aynı sıralama kuralı ABD'de de ölçüldü (S&P 100, RAPOR_21) ve testte tutmadı." + ek
                            + " Bu hisse için panelde testte tutan bir alım kuralı yok; yukarıdaki liste BIST içindir.")
        else:
            out["cumle"] = (f"{kod} bu sıralamada yok: sıralama yalnızca BIST'in büyük hisseleri için ölçüldü. "
                            "Bu hisse için panelde testte tutan bir alım kuralı yok.")
        return out
    if sembol not in liste:
        out["cumle"] = (f"{kod} sıralama listesinde yok (liste BIST30 civarı {len(liste)} büyük hisse). "
                        "Bu hisse için panelde testte tutan bir alım kuralı yok.")
        return out
    sira = liste.index(sembol) + 1
    out["sira"] = sira
    gruplar = (sira_kayit or {}).get("gruplar")
    boy = (sira_kayit or {}).get("grup_boy", 5)
    dg = ((sira_kayit or {}).get("donem") or {}).get("dogrulama") or {}
    grup = gruplar[min((sira - 1) // boy, len(gruplar) - 1)] if gruplar else None
    out["grup"] = grup
    gecmis = dg.get("grup", {}).get(grup) if grup else None
    gecmis_txt = f" Geçmişte bu sıradaki hisseler sonraki ay XU100'e göre ortalama {_yz(gecmis)} gitti (2024–2025, maliyetsiz)." \
        if gecmis is not None else ""
    if sira <= ilk_n:
        out["renk"] = "poz"
        out["cumle"] = (f"{kod} bu ayın ilk {ilk_n}'inde: {len(liste)} hisse içinde {sira}." + gecmis_txt
                        + " Bu bir aylık göreli güçtür; fiyatın yükseleceğini söylemez.")
    elif gruplar and grup == gruplar[-1]:
        out["renk"] = "neg"
        out["cumle"] = (f"{kod} sıralamanın en altında: {len(liste)} hisse içinde {sira}." + gecmis_txt
                        + " Göreli olarak zayıf; bu grup geçmişte endeksin gerisinde kaldı.")
    else:
        out["cumle"] = (f"{kod} sıralamanın ortasında: {len(liste)} hisse içinde {sira}." + gecmis_txt
                        + " Ortadaki gruplar geçmişte endekse yakın ve düzensiz gitti; sıralama bu hisse için belirgin bir şey söylemiyor.")
    return out


def _abd_ozeti(sembol, k):
    """ABD hissesi: S&P 100 sıralaması (RAPOR_21 geçtiyse)."""
    import pandas as pd
    liste = [x["sembol"] for x in k["son"]["liste"]]
    ilk_n = k.get("ilk_n", S.ILK_N)
    t = pd.Timestamp(k["son"]["tarih"])
    dg = (k.get("dogrulama") or {}).get("fazla_xu")
    out = {"tarih": _tarih(k["son"]["tarih"]), "degisim": f"{(t + pd.offsets.BMonthEnd(0)).normalize():%d.%m.%Y}",
           "ilk": liste[:ilk_n], "liste_n": len(liste), "ilk_n": ilk_n, "gecti": True, "sira": None, "grup": None,
           "renk": "ai", "grup_gecti": False, "grup_zayif": False, "piyasa": "ABD"}
    gecmis = f" Bu kuralın ilk {ilk_n}'i test görmemiş dönemde S&P 500'ü ayda ortalama {_yz(dg)} geçti (maliyet sonrası)." \
        if dg is not None else ""
    if sembol not in liste:
        out["cumle"] = f"{sembol} ABD sıralama evreninde (S&P 100) yok; bu hisse için testte tutan bir alım kuralı yok."
        return out
    sira = liste.index(sembol) + 1
    out["sira"] = sira
    if sira <= ilk_n:
        out["renk"] = "poz"
        out["cumle"] = (f"{sembol} bu ayın ABD ilk {ilk_n}'inde: {len(liste)} hisse içinde {sira}." + gecmis
                        + " Bu bir aylık göreli güçtür; fiyatın yükseleceğini söylemez.")
    else:
        out["cumle"] = (f"{sembol} ABD sıralamasında {len(liste)} hisse içinde {sira}." + gecmis
                        + " Sıra grupları ABD'de ayrıca ölçülmedi; ilk " + str(ilk_n) + " dışındaki sıra için belirgin bir şey söylenemez.")
    return out


IYILESTIRME_DOSYA = S.SONUC_DOSYA.with_name("siralama_iyilestirme.json")   # RAPOR_20


def siralama_denemeleri_notu(iyi=None, abd=None, sek=None):
    """Sıralama aracı için: kuralı güçlendirme denemeleri (RAPOR_20) ve ABD denemesi (RAPOR_21), JSON'dan. Yoksa ""."""
    iyi = iyi if iyi is not None else _json(IYILESTIRME_DOSYA)
    abd = abd if abd is not None else _json(ABD_DOSYA)
    sek = sek if sek is not None else _json(SEKTOR_DOSYA)
    ad = {"artik": "piyasadan arındırılmış momentum", "uyari": "kanıtlı uyarı görülen hisseyi atlamak",
          "tampon": "elde olanı ilk 10'da kaldıkça tutmak"}
    par = []
    if iyi and iyi.get("karar"):
        sec = iyi.get("secilen")
        gecmeyen = [ad[k] for k, v in iyi["karar"].items() if not v.get("gecti") and k in ad]
        par.append("Kuralı güçlendirmek için üç aday ölçüldü (RAPOR_20): " + ", ".join(ad[k] for k in iyi["karar"] if k in ad) + ". "
                   + (f"Şartı geçen ve kurala eklenen: {ad.get(sec, sec)}." if sec else
                      "Hiçbiri iki evrende ve üç dönemde birden mevcut kuralı geçemedi; kural değişmedi.")
                   + (f" Geçmeyen: {', '.join(gecmeyen)}." if sec and gecmeyen else ""))
    if abd and "gecti" in abd:
        dg = abd.get("donem") or {}
        par.append("Aynı kural ABD'de (S&P 100) de ölçüldü (RAPOR_21): " + ("geçti." if abd["gecti"] else
                   "tutmadı" + (f"; aylık fark S&P 500'e göre {_yz(dg['gelistirme']['fazla_idx'])} / "
                                f"{_yz(dg['dogrulama']['fazla_idx'])} / {_yz(dg['son_sinav']['fazla_idx'])} "
                                "(2018–2023 / 2024–2025 / son 12 ay)." if all(k in dg for k in ("gelistirme", "dogrulama", "son_sinav")) else ".")))
    if sek and "gecti" in sek:
        dg = sek.get("donem") or {}
        par.append("ABD'de sektör ETF rotasyonu (en güçlü 3 sektör) da ölçüldü (RAPOR_23): " + ("geçti." if sek["gecti"] else
                   "tutmadı" + (f"; aylık fark S&P 500'e göre {_yz(dg['gelistirme']['fazla_idx'])} / {_yz(dg['dogrulama']['fazla_idx'])} / "
                                f"{_yz(dg['son_sinav']['fazla_idx'])}." if all(k in dg for k in ("gelistirme", "dogrulama", "son_sinav")) else ".")))
    return " ".join(par)


_AY_AD = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def tutma_ayi(secim_gunu):
    """Seçim gününden sonraki ay, ör. '2026-11-30' → 'Aralık 2026' (portföyün tutulduğu ay)."""
    import pandas as pd
    t = pd.Timestamp(secim_gunu) + pd.offsets.MonthBegin(1)
    return f"{_AY_AD[t.month - 1]} {t.year}"


def aylar_satirlari(kayit=None):
    """siralama.json "aylar" → panel tablosu satırları (yeniden eskiye) ve özet cümlesi. Yoksa ([], "")."""
    kayit = kayit if kayit is not None else S.son_siralama_oku()
    aylar = (kayit or {}).get("aylar") or []
    if not aylar:
        return [], ""
    satir = []
    for z in reversed(aylar):
        satir.append({"Ay": tutma_ayi(z["secim_gunu"]) + ("" if z["tamam"] else f" (sürüyor, {_tarih(z['son_gun'])} itibarıyla)"),
                      "Seçilen 5 hisse": ", ".join(z["secim"]),
                      "Portföy": z["getiri"], "XU100": z["endeks"], "Fark": z["fark"]})
    f = [z["fark"] for z in aylar if z["tamam"] and z["fark"] is not None]
    if not f:
        return satir, ""
    gecen = sum(x > 0 for x in f)
    ozet = (f"Son {len(f)} tamamlanan ayda portföy XU100'ü {gecen} ayda geçti, {len(f) - gecen} ayda geride kaldı; "
            f"aylık ortalama fark {_yz(sum(f) / len(f))} (maliyetsiz). En kötü ay {_yz(min(f))}: kural her ay kazandırmaz.")
    return satir, ozet


def suren_ay_cumlesi(kayit=None):
    """Kart için: bu ay tutulan portföyün şu ana kadarki sonucu. Yoksa ""."""
    kayit = kayit if kayit is not None else S.son_siralama_oku()
    aylar = (kayit or {}).get("aylar") or []
    if not aylar or aylar[-1]["tamam"] or aylar[-1]["getiri"] is None or aylar[-1]["endeks"] is None:
        return ""
    z = aylar[-1]
    return (f"Şu an tutulan portföy ({_tarih(z['secim_gunu'])} seçimi: {', '.join(z['secim'])}) bu ay {_tarih(z['son_gun'])} "
            f"kapanışına kadar {_yz(z['getiri'])}, XU100 {_yz(z['endeks'])}.")
