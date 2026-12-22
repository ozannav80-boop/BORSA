"""Sade karar dili (PLAN.md 37, 1. adım): her analizin çıktısı dört durumdan biri.

    İşlem Koşulu Uygun · Teyit Bekleniyor · Uzak Dur · Senaryo Geçersiz

Arkadaki hesap (islem_plani kartı, enstrüman profili, veri denetimi, senaryo geçerliliği) değişmez; burası yalnızca onu
tek dile çevirir. Eşleme:
  - veri eksik / kısa / NaN, düşük likidite, endeks ............................ Uzak Dur (neden yazılır)
  - gün içinde zarar kes ya da TP1 görüldü, güncel R/Ö eşik altı, veri bayat ...... Senaryo Geçersiz
  - ŞİMDİ ALINABİLİR ........................................................... İşlem Koşulu Uygun
  - ŞU OLURSA AL, KIRILIMDA AL .................................................. Teyit Bekleniyor
  - UZAK DUR .................................................................... Uzak Dur
  - AÇIĞA SATIŞ: spot hissede / ABD / emtia'da Uzak Dur (VİOP yönlendirmesi yapılmaz); yalnızca VİOP profilinde
    "İşlem Koşulu Uygun (açığa satış)".
  - R/Ö (TP1) < 1,5 ............................................................ Uzak Dur (düşük kalite, pas)
"İşlem Koşulu Uygun" bir emir değildir: kartın ölçüm notu (çoğunda "geçmiş testte kanıtlanmadı") her zaman yanında durur.
Streamlit'siz.
"""
import gecerlilik as G

DURUMLAR = {"uygun": "İşlem Koşulu Uygun", "teyit": "Teyit Bekleniyor", "uzak": "Uzak Dur", "gecersiz": "Senaryo Geçersiz"}
RENK = {"uygun": "poz", "teyit": "ai", "uzak": "neg", "gecersiz": "turuncu"}
KURAL_NOTU = ("Kural: şartlar günlük kapanışla oluşmazsa işlem yok. Zarar kes girişle birlikte verilir, sonradan "
              "genişletilmez. Hedefe ya da zarar kese gelmeden plan değiştirilmez.")
YAPI_AD = {"yükselen tepe-dip": "yükselen tepe ve dipler (yükseliş yapısı)",
           "alçalan tepe-dip": "alçalan tepe ve dipler (düşüş yapısı)", "karışık": "yatay / kararsız yapı",
           "belirsiz": "yapı okunamadı (veri az)"}


def _f(x):
    from ozet import _f as f
    return f(x)


# ---------------------------------------------------------------- PLAN.md 39: tek kaynak, rejim, piyasa, fren
# Haftalık yapı tek sözlükten: yapı motoru kodları (yukselis/dusus/yatay/None) ve islem_plani.haftalik_yapi metinleri
# aynı etikete çevrilir. Ekranda haftalık yapı yapı motorundan (tamamlanmış haftalar) gelir; okunamazsa islem_plani'den.
HTF_KOD = {"yukselis": "yukselis", "yükselen tepe-dip": "yukselis", "dusus": "dusus", "alçalan tepe-dip": "dusus",
           "yatay": "yatay", "karışık": "yatay", "belirsiz": None, None: None}
HTF_AD = {"yukselis": "yükseliş (yükselen tepe ve dipler)", "dusus": "düşüş (alçalan tepe ve dipler)",
          "yatay": "yatay / kararsız", None: "okunamadı"}
REJIM_AD = {"YUKSELEN": "yükselen trend", "DUSEN": "düşen trend", "YATAY": "yatay / kararsız",
            "OYNAK": "aşırı oynak", None: "okunamadı"}
REJIM_ETIKET = "Rejim (ana trend, 50/200 gün)"      # kısa vadeli eğilimle karışmasın diye ne ölçtüğü yazılır
REJIM_ESIK = {"YUKSELEN": G.KALITE_ESIK, "DUSEN": 2.0, "YATAY": 2.0, None: 2.0}   # OYNAK: yeni kısa vade girişi yok
PIYASA_AD = {"yesil": "yeşil", "sari": "sarı (yarım boyut)", "kirmizi": "kırmızı (yeni alım yok)", None: "okunamadı"}
PIYASA_KIRMIZI = "Hissede şart oluştu ama piyasa ışığı kırmızı; piyasa düzelmeden alım yok."   # tarayıcının cümlesi
PIYASA_KIRMIZI_NOT = "Piyasa ışığı kırmızı: şart oluşsa da piyasa düzelmeden alım yok."


def htf_kod(yapi=None, yedek=None):
    """Haftalık yapının tek kodu: önce yapı motoru (yapi: oku() çıktısı ya da kod), okunamazsa islem_plani metni."""
    if isinstance(yapi, dict):
        yapi = yapi.get("htf")
    k = HTF_KOD.get(yapi, yapi if yapi in HTF_AD else None)
    if k is None and yedek is not None:
        k = HTF_KOD.get(yedek)
    return k


def htf_yazi(yapi=None, yedek=None):
    """Haftalık yapının ekrandaki sözü: yapı son dip/tepenin kapanışla kırılmasıyla bozulduysa öyle yazılır."""
    k = htf_kod(yapi, yedek)
    if isinstance(yapi, dict) and yapi.get("htf_bozuldu"):
        from yapi_motoru import BOZULDU_AD
        return BOZULDU_AD.get(k, HTF_AD[k])
    return HTF_AD[k]


def rejim_oku(d):
    """Son kapanmış günün rejimi (rejim.rejim_serisi): {'kod', 'ad', 'esik'}. Veri kısa / NaN ise kod None (okunamadı);
    hata vermez."""
    kod = None
    try:
        import rejim as R
        if d is not None and len(d) >= 230:
            x = R.rejim_serisi(d)["REJIM"].iloc[-1]
            kod = x if x in REJIM_AD else None
    except Exception:          # rejim yalnızca eşiği sıkılaştırır; okunamazsa en sıkı eşik uygulanır
        kod = None
    return {"kod": kod, "ad": REJIM_AD[kod], "esik": REJIM_ESIK.get(kod)}


def piyasa_oku(xu_kapali):
    """BIST100 piyasa ışığı (tarayıcı ile aynı trader_kurulum.piyasa_isigi). xu_kapali: kapanmış mumlar. Dönüş: {durum,
    ad}; veri yoksa durum None."""
    try:
        import trader_kurulum as T
        d = T.piyasa_isigi(xu_kapali).get("durum") if xu_kapali is not None else None
    except Exception:
        d = None
    return {"durum": d if d in PIYASA_AD else None, "ad": PIYASA_AD.get(d, PIYASA_AD[None])}


def yon_yapi(kisa, uzun=None, yapi=None):
    """Tek satır, üç ayrı etiket (PLAN.md 39): 'Yapı (haftalık): yükseliş (…) · Kısa vadeli eğilim (günlük): aşağı ·
    Uzun vade eğilimi: yukarı'. yapi: yapı motoru okuması / kodu ya da islem_plani metni."""
    yedek = (uzun or (kisa if kisa.get("vade") == "uzun" else {}) or {}).get("haftalik_yapi")
    par = [f"Yapı (haftalık): {htf_yazi(yapi, yedek)}"]
    if kisa.get("vade") == "uzun":
        par.append(f"Uzun vade eğilimi: {kisa.get('yon') or '—'}")
    else:
        par.append(f"Kısa vadeli eğilim (günlük): {kisa.get('yon') or '—'}")
        if uzun and uzun is not kisa:
            par.append(f"Uzun vade eğilimi: {uzun.get('yon') or '—'}")
    return " · ".join(par)


def karar(k, profil, veri=None, gec=None, uzun=None, yapi=None, olcum=None, rejim=None, piyasa=None, fren=None):
    """k: islem_plani.kart() (kısa ya da uzun vade). profil: enstruman.Profil. veri: enstruman.veri_durumu().
    gec: gecerlilik.denetle(). PLAN.md 39 (yalnız daha temkinli yapar; verilmezse eski davranış): rejim: rejim_oku()
    (yalnız kısa vade: eşik sıkılaşır, aşırı oynakta giriş yok); piyasa: piyasa_oku() (yalnız BIST spot kısa vade:
    kırmızıda Uygun → Teyit); fren: risk.gunluk.koruma() (aktifse Uygun → Uzak Dur).
    Dönüş: {durum, etiket, renk, alt_etiket, yon_yapi, piyasa_yapi, neden, bekle, giris, gecersizlik, tp1, tp2, rr1, rr2,
    kalite, esik, kural, olcum, plan_goster, ...}."""
    k = k or {}
    p, du = k.get("plan"), k.get("durum", "uzak_dur")
    m = k.get("metin") or {}
    yon = -1 if du == "aciga_satis" else 1
    kisa = k.get("vade") != "uzun"
    rj = rejim if kisa else None
    pi = piyasa if (kisa and profil is not None and profil.tur == "bist_spot") else None
    esik = (rj.get("esik") if rj else None) or G.KALITE_ESIK
    hk = htf_kod(yapi, (uzun or (k if not kisa else {}) or {}).get("haftalik_yapi"))
    out = {"alt_etiket": k.get("ad"), "yon_yapi": yon_yapi(k, uzun, yapi), "kural": KURAL_NOTU, "olcum": olcum,
           "neden": None, "giris": m.get("alim") or "Şu an giriş şartı yok.",
           "gecersizlik": m.get("zarar") or "İşlem yok, zarar kes yok.", "tp1": None, "tp2": None, "rr1": None,
           "rr2": None, "kalite": "yok", "plan_goster": bool(p), "esik": esik, "htf": hk, "htf_ad": htf_yazi(yapi, (uzun or (k if not kisa else {}) or {}).get("haftalik_yapi")),
           "rejim": rj, "piyasa": pi, "fren": fren, "bekle": None, "vade": "kisa" if kisa else "uzun"}
    par = ([f"{REJIM_ETIKET}: {rj['ad']}"] if rj else []) + [out["yon_yapi"]] + ([f"Piyasa (BIST100): {pi['ad']}"] if pi else [])
    out["piyasa_yapi"] = " · ".join(par)
    if p:
        out["tp1"], out["tp2"] = p.get("tp1"), p.get("tp2")
        out["rr1"] = G.rr(p.get("giris"), p.get("stop"), p.get("tp1"), yon)
        out["rr2"] = G.rr(p.get("giris"), p.get("stop"), p.get("tp2"), yon) if p.get("tp2") is not None else None
        out["kalite"] = "yok" if out["rr1"] is None else "dusuk" if out["rr1"] < esik else "yeterli"
    if k.get("tekrar_bak") is not None and du != "aciga_satis":
        out["bekle"] = f"{_f(k['tekrar_bak'])} üstünde günlük kapanış."

    def son(durum, neden=None, plan=True):
        out.update(durum=durum, etiket=DURUMLAR[durum], renk=RENK[durum])
        if neden:
            out["neden"] = neden
        if not plan:
            out["plan_goster"] = False
            out["giris"] = "Şu an giriş şartı yok." + (f" Tekrar bakılacak yer: {_f(k['tekrar_bak'])} üstünde günlük kapanış."
                                                       if k.get("tekrar_bak") is not None and du != "aciga_satis" else "")
            out["gecersizlik"] = "İşlem yok, zarar kes yok."
            out.update(tp1=None, tp2=None, rr1=None, rr2=None, kalite="yok")
        return out

    if veri is not None and not veri.get("tamam", True):
        return son("uzak", " ".join(veri.get("nedenler") or ["Veri yetersiz."]), plan=False)
    if gec and gec.get("durum") == "gecersiz":
        return son("gecersiz", gec.get("neden"), plan=False)
    if du == "aciga_satis" and profil is not None and profil.aciga_satis != "serbest":
        from islem_plani import satis_nedeni
        ned = satis_nedeni(k)
        if profil.aciga_satis == "viop":
            ned += " Bu bir spot hisse grafiği; açığa satış senaryosu yalnızca Araçlar → VİOP ekranında değerlendirilir."
        return son("uzak", ned, plan=False)
    if p and out["kalite"] == "dusuk":
        ek = (f" Rejim {rj['ad']}: kısa vade eşiği daha sıkı." if rj and esik > G.KALITE_ESIK
              and out["rr1"] >= G.KALITE_ESIK else "")
        return son("uzak", f"Düşük kalite: TP1'e göre risk/ödül 1 : {G._o(out['rr1'])} (eşik {G._o(esik)}).{ek} Pas.",
                   plan=False)
    if p and out["kalite"] == "yok":
        return son("uzak", "Risk/ödül hesaplanamadı (zarar kes ya da hedef eksik). Pas.", plan=False)
    if p and rj and rj.get("kod") == "OYNAK":
        return son("uzak", "Aşırı oynak rejim: yeni kısa vade girişi yok; oynaklık normale dönene kadar bekle.", plan=False)
    if du in ("simdi_al", "aciga_satis"):
        if fren and fren.get("aktif"):
            return son("uzak", fren.get("neden"), plan=False)
        if pi and pi.get("durum") == "kirmizi" and du == "simdi_al":
            return son("teyit", PIYASA_KIRMIZI)
        return son("uygun", k.get("neden") or None)
    if du in ("bekleme_emri", "kirilimda_al"):
        ned = [x for x in ((gec or {}).get("neden"),
                           PIYASA_KIRMIZI_NOT if pi and pi.get("durum") == "kirmizi" else None,
                           fren.get("neden") if fren and fren.get("aktif") else None) if x]
        return son("teyit", " ".join(ned) or None)
    ned = k.get("neden") or None
    if gec and gec.get("durum") == "beklemede" and gec.get("neden"):
        ned = ((ned + " ") if ned else "") + gec["neden"]
    return son("uzak", ned, plan=False)


def hedef_satiri(kd):
    """'TP1 333,00 (R/Ö 1 : 2,1) · TP2 345,00 (R/Ö 1 : 3,0)' ya da '—'."""
    if not kd.get("plan_goster") or kd.get("tp1") is None:
        return "—"
    s = f"TP1 {_f(kd['tp1'])}" + (f" (R/Ö 1 : {G._o(kd['rr1'])})" if kd.get("rr1") is not None else "")
    if kd.get("tp2") is not None:
        s += f" · TP2 {_f(kd['tp2'])}" + (f" (R/Ö 1 : {G._o(kd['rr2'])})" if kd.get("rr2") is not None else "")
    return s


BASLIK = ("Durum", "Piyasa ve yapı", "Plan / şartlar")
KURAL_KISA = "Kural: şart günlük kapanışla oluşmazsa işlem yok; zarar kes sonradan genişletilmez."
FREN_KISA = "Günde −2R kayıpta ya da üst üste 3 zararda o gün yeni işlem yok."
GECERSIZ_EK = "Geçersiz – yeni kurgu bekleniyor: eski plan uygulanmaz; plan son kapanışla yeniden kurulunca bakılır."


def _yazi(x, yedek="—"):
    if x is None or (isinstance(x, float) and x != x):
        return yedek
    x = str(x).strip()
    return x or yedek


def tarama_notu(oz, sembol, plan_gunu=None):
    """PLAN.md 40: hisse bugünkü BIST 50 taramasının UYGUN listesindeyse tek cümle (Özet kutusu ile Bugün aynı şeyi
    anlatsın). oz: bugun.ozet_oku() (None olabilir). plan_gunu: kartın son kapanış günü; tarama başka güne aitse None."""
    if not isinstance(oz, dict):
        return None
    z = next((x for x in oz.get("uygun") or [] if isinstance(x, dict) and x.get("sembol") == sembol), None)
    if z is None:
        return None
    try:
        import pandas as pd
        if plan_gunu is not None and oz.get("veri_gunu") and pd.Timestamp(oz["veri_gunu"]).date() != pd.Timestamp(plan_gunu).date():
            return None
        import trader_kurulum as T
        ad = "kısa vade planı" if z.get("kaynak") == "kisa" else f"{T.AD.get(z.get('kaynak'), z.get('kaynak'))} kurulumu"
        return (f"BIST 50 taraması bugün bu hisseyi {ad} ile uygun saydı (giriş {_f(z.get('giris'))}, zarar kes "
                f"{_f(z.get('stop'))}, TP1 {_f(z.get('tp1'))}, R/Ö 1 : {G._o(z.get('rr'))}).")
    except Exception:
        return None


def cikti(kd, lot=None):
    """PLAN.md 39: sabit sıra, dört bölüm → [(başlık, [satır, ...])]:
    1) Durum, 2) Piyasa ve yapı, 3) Plan / şartlar (yalnız Uygun / Teyit), 4) Neden işlem yok / Ne bekleniyor / Kural notu.
    kd: karar() çıktısı (eksik olabilir). lot: kasa_riski() metni. Hiçbir girdide hata vermez."""
    kd = kd if isinstance(kd, dict) else {}
    du = kd.get("durum") if kd.get("durum") in DURUMLAR else "uzak"
    et = _yazi(kd.get("etiket"), DURUMLAR[du])
    plan = bool(kd.get("plan_goster"))
    s1 = [et + (f" · plan türü: {kd['alt_etiket']}" if plan and kd.get("alt_etiket") else "")]
    s2 = [_yazi(kd.get("piyasa_yapi") or kd.get("yon_yapi"), "Piyasa ve yapı okunamadı.")]
    y = kd.get("yapi") if isinstance(kd.get("yapi"), dict) else None
    if y and y.get("metin"):
        par = [x for x in str(y["metin"]).split(" · ") if not x.startswith("Haftalık:")]
        if par:
            s2.append("Günlük yapı: " + " · ".join(par).replace("Günlük: ", "", 1)
                      + (f" · {y['sart']}" if y.get("sart") else "") + (" (harita, karar değil)" if y.get("not") else ""))
    if plan:
        s3 = [f"Tetikleyici: {_yazi(kd.get('giris'))}", f"Zarar kes / geçersizlik: {_yazi(kd.get('gecersizlik'))}",
              f"Hedefler: {hedef_satiri(kd)}"]
        if lot:
            s3.append(f"Lot ve kasa riski: {lot}")
    else:
        s3 = ["Plan yok: şu an giriş şartı oluşmadı, zarar kes ve hedef verilmez."]
    s4 = []
    ned = _yazi(kd.get("neden"), "")
    tn = kd.get("tarama") if isinstance(kd.get("tarama"), str) else None
    if tn and du != "uygun":
        s4.append(tn + " Bu kutu yalnız kısa vade planına bakar ve kuralları daha sıkıdır; buradaki neden aşağıda.")
    if du == "uygun":
        b4 = "Kural notu"
        s4 += [ned] if ned else []
    elif du == "teyit":
        b4 = "Ne bekleniyor"
        s4.append(ned or "Tetikleyici henüz oluşmadı: şart günlük kapanışla gerçekleşmeden işlem yok.")
    else:
        b4 = "Neden işlem yok"
        s4.append(ned or "Şu an giriş şartı yok.")
        if du == "gecersiz":
            s4.append(GECERSIZ_EK)
        if kd.get("bekle"):
            s4.append(f"Ne beklenecek: {kd['bekle']}")
    fr = kd.get("fren")
    s4.append(KURAL_KISA + (" " + FREN_KISA if isinstance(fr, dict) and fr.get("kural") else ""))
    return [(BASLIK[0], s1), (BASLIK[1], s2), (BASLIK[2], s3), (b4, s4)]


VARSAYILAN_RISK = {"kisa": 0.005, "uzun": 0.01}     # islem_plani KISA / UZUN risk oranıyla aynı


def _para(x, para):
    from tarayici import fiyat_yaz
    return f"{fiyat_yaz(x)} {para}".rstrip()


def kasa_riski(plan, sermaye, risk, bist=True, para="TL", sembol=None, kesirli=False):
    """Özet kartının lot satırı (PLAN.md 38): Araçlar → Risk ile aynı hesap (risk.boyut.risk_hesabi: komisyon + kayma,
    fiyat adımı, %1 üst sınır). plan: {giris, stop, tp1, tp2}. Dönüş: {metin, kalite, lot} ya da None (sermaye / plan
    yoksa). Hesap engel verirse lot yazılmaz, nedeni yazılır."""
    if not plan or not sermaye or plan.get("giris") is None or plan.get("stop") is None:
        return None
    from risk.boyut import risk_hesabi, yz_ek
    try:
        r = risk_hesabi(sermaye, plan["giris"], plan["stop"], plan.get("tp1"), risk=str(risk), sembol=sembol, bist=bist,
                        kesirli=kesirli, hedef2=plan.get("tp2"))
    except (TypeError, ValueError, ArithmeticError) as e:
        return {"metin": f"Lot hesaplanamadı ({type(e).__name__}).", "kalite": "yok", "lot": None}
    if r["engel"]:
        return {"metin": f"Lot hesaplanmadı: {r['engel']}.", "kalite": "yok", "lot": None}
    lot = (f"{r['lot']:,.6f}".rstrip("0").rstrip(".") if kesirli else f"{int(r['lot']):,}").replace(",", ".")
    s = (f"{lot} lot (≈ {_para(r['pozisyon_tl'], para)}) · zarar keste −{_para(r['stop_kayip'], para)} "
         f"(kasanın {yz_ek(r['stop_oran'], 2)})")
    if r["hedef_kazanc"] is not None:
        from tarayici import rr_yaz
        s += f" · TP1'de +{_para(r['hedef_kazanc'], para)} · masraf sonrası R/Ö {rr_yaz(r['rr_net'])}"
    par = [s]
    if r.get("kalite") == "dusuk":
        par.append(f"Pas – düşük kalite: masraf sonrası R/Ö {G._o(G.KALITE_ESIK)}'in altında")
    par += [u for u in r["uyarilar"] if not (r.get("kalite") == "dusuk" and u.startswith("Hedef riske göre küçük"))]
    return {"metin": ". ".join(p.rstrip(". ") for p in par) + ".", "kalite": r.get("kalite"), "lot": r["lot"]}


def tarayici_durumu(sonuc, eski=False):
    """BIST 50 tarayıcı sonucu (tarayici.UYGUN / BEKLE / UZAK / VERI_YOK) → dört durumdan biri. eski: tarama son
    kapanmış günden eski (kartlar güncellenmeli)."""
    if eski:
        return "gecersiz"
    return {"uygun": "uygun", "bekle": "teyit"}.get(str(sonuc).lower(), "uzak")
