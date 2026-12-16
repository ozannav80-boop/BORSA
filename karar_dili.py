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


def yon_yapi(kisa, uzun=None, yapi=None):
    """Tek satır: 'Kısa vade yukarı · uzun vade yukarı · haftalık: yükselen tepe ve dipler (yükseliş yapısı)'."""
    par = [f"{'Uzun' if kisa.get('vade') == 'uzun' else 'Kısa'} vade {kisa.get('yon', '—')}"]
    if uzun and uzun is not kisa:
        par.append(f"uzun vade {uzun.get('yon', '—')}")
    hy = yapi or (uzun or {}).get("haftalik_yapi")
    if hy:
        par.append("haftalık: " + YAPI_AD.get(hy, hy))
    return " · ".join(par)


def karar(k, profil, veri=None, gec=None, uzun=None, yapi=None, olcum=None):
    """k: islem_plani.kart() (kısa ya da uzun vade). profil: enstruman.Profil. veri: enstruman.veri_durumu().
    gec: gecerlilik.denetle(). Dönüş: {durum, etiket, renk, alt_etiket, yon_yapi, neden, giris, gecersizlik, tp1, tp2,
    rr1, rr2, kalite, kural, olcum, plan_goster}."""
    k = k or {}
    p, du = k.get("plan"), k.get("durum", "uzak_dur")
    m = k.get("metin") or {}
    yon = -1 if du == "aciga_satis" else 1
    out = {"alt_etiket": k.get("ad"), "yon_yapi": yon_yapi(k, uzun, yapi), "kural": KURAL_NOTU, "olcum": olcum,
           "neden": None, "giris": m.get("alim") or "Şu an giriş şartı yok.",
           "gecersizlik": m.get("zarar") or "İşlem yok, zarar kes yok.", "tp1": None, "tp2": None, "rr1": None,
           "rr2": None, "kalite": "yok", "plan_goster": bool(p)}
    if p:
        out["tp1"], out["tp2"] = p.get("tp1"), p.get("tp2")
        out["rr1"] = G.rr(p.get("giris"), p.get("stop"), p.get("tp1"), yon)
        out["rr2"] = G.rr(p.get("giris"), p.get("stop"), p.get("tp2"), yon) if p.get("tp2") is not None else None
        out["kalite"] = G.kalite(out["rr1"])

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
        ned = "Kısa vadede yön aşağı: alım şartı yok."
        if profil.aciga_satis == "viop":
            ned += " Bu bir spot hisse grafiği; açığa satış senaryosu yalnızca Araçlar → VİOP ekranında değerlendirilir."
        return son("uzak", ned, plan=False)
    if p and out["kalite"] == "dusuk":
        return son("uzak", f"Düşük kalite: TP1'e göre risk/ödül 1 : {G._o(out['rr1'])} (eşik {G._o(G.KALITE_ESIK)}). Pas.",
                   plan=False)
    if p and out["kalite"] == "yok":
        return son("uzak", "Risk/ödül hesaplanamadı (zarar kes ya da hedef eksik). Pas.", plan=False)
    if du in ("simdi_al", "aciga_satis"):
        return son("uygun", k.get("neden") or None)
    if du in ("bekleme_emri", "kirilimda_al"):
        return son("teyit", (gec or {}).get("neden"))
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
