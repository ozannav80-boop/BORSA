"""Analiz nesnesinin sunumu (SARTNAME.md madde 5). Hesap YAPMAZ: yalnız Analiz alanlarını biçimlendirir.

Özet, Analiz, Trader koçu, grafik çizgileri, Telegram ve PDF metni buradan çıkar; böylece ekranlar arası sayı farkı olamaz.
Tek istisna `kendi_plani`: kullanıcının yazdığı plan, motorun AYNI kurallarıyla (net kazanç/zarar oranı, en az 1 ATR zarar kes,
lot formülü, fiyat adımı) değerlendirilir. Streamlit'siz. Yatırım tavsiyesi değildir.
"""
import html
import json
import math
import re
from pathlib import Path

import anlatim_motoru as _am
from analiz_motoru import (GECTI, GUNLUK_LIMIT, RO_MIN, TAVSIYE_DEGIL, YOK_METNI, ZK_MIN_ATR, _f, _t, _y, araligi, ay_sonu_adi as _ay_sonu, buyuk_bas,
                           fiyat_adimi, net_ro, yuvarla)

RENK = {"GÜÇLÜ": "#10B981", "ORTA": "#F59E0B", "ZAYIF": "#EF4444", "BEKLE": "#F59E0B", "UZAK DUR": "#EF4444",
        "VERİ YOK": "#9CA3AF", "VERİ YETERSİZ": "#9CA3AF"}
GRI, YAZI = "#9CA3AF", "#E5E7EB"


def _e(x):
    return html.escape(str(x))


def giris_rengi(k):
    """ŞARTLAR TAMAM yalnız kuralın testi geçtiyse yeşildir; değilse turuncu (kanıtsız)."""
    if k["giris"] == "ŞARTLAR TAMAM":
        return "#10B981" if k.get("kanit") == GECTI else "#F59E0B"
    return RENK.get(k["giris"], "#F9FAFB")


def alim_satirlari(a):
    """Alım yeri: [(başlık, metin)]. Yalnız kapılardan; uygun kapı yoksa 'Yok' ve nedenleri. Fiyat uydurulmaz."""
    k, kp = a.karar, a.seviyeler["kapilar"]
    if k["giris"] == "UZAK DUR":
        return [("Aranmıyor", "Karar UZAK DUR olduğu için alım yeri verilmez.")]
    if k["giris"] == "VERİ YETERSİZ":
        return [("Hesaplanmadı", "Veri eksik ya da eski.")]
    if not kp["uygunlar"]:
        bas = buyuk_bas
        return [("Yok", YOK_METNI + "."), ("Geri çekilmede", bas(kp["geri_cekilme"]["neden"]) + "."),
                ("Kırılımda", bas(kp["kirilim"]["neden"]) + ".")]
    out = []
    for z in kp["uygunlar"]:
        bas, m = z["kural"].split(": ", 1)
        out.append((bas, f"{m}. Bu alımın zarar kesi {_f(z['zarar_kes'])}, hedefi {_f(z['hedef'])}."
                    + (f" Giriş payı çok dar: {_f(z['en_fazla'])} üstünde açılırsa plan geçersizdir." if z["pay_dar"] else "")))
    g, t = kp["geri_cekilme"], _am.inis_dibi_kirar(a)
    if t is not None:
        out.append(("Not", f"Fiyat {_f(g['ust'])} fiyatına inerse son dip {_f(t)} altına da inmiş olur; o gün karar yeniden hesaplanır, "
                           "UZAK DUR'a dönebilir."))
    if a.piyasa.get("isik") == "kirmizi":
        out.append(("Dikkat", "Borsa zayıfken bu yerler yalnız izlenir, alım yapılmaz."))
    return out


def merdiven(a):
    """Fiyat merdiveni (yukarıdan aşağı): [(fiyat, etiket, açıklama, tür)]. tür: direnc / destek / fiyat / zayif / hareketli."""
    sv = a.seviyeler
    gc = sv["kapilar"]["geri_cekilme"]                           # kart "henüz denenmedi" diyorsa aynı satırda yinelenmez
    kartta = gc["kod_bolge"] if a.karar["giris"] == "BEKLE" and gc["kod"] == "denenmedi" and not sv["kapilar"]["uygunlar"] else None
    s = [(b["ana"], "Direnç " + araligi(b), b["neden"] + ("" if b["rol"] == "direnç" else "; altına son inişten sonra henüz denenmedi"), "direnc")
         for b in sv["direncler"]]
    s += [(b["ana"], "Destek " + araligi(b), b["neden"] + ("" if b["rol"] == "destek" or b is kartta else "; üstüne son çıkıştan sonra henüz denenmedi"), "destek")
          for b in sv["destekler"]]
    yazilan = {id(b) for b in sv["direncler"] + sv["destekler"] + [sv["icinde"]] if b}
    if a.karar["giris"] in ("BEKLE", "ŞARTLAR TAMAM"):            # alım yerinin seviyesi üçüncü sırada kalsa da merdivende durur
        s += [(z["bolge"]["ana"], ("Direnç " if z["bolge"]["alt"] > a.fiyat else "Destek ") + araligi(z["bolge"]),
               z["bolge"]["neden"] + "; alım yeri bu seviyeye bağlı", "direnc" if z["bolge"]["alt"] > a.fiyat else "destek")
              for z in sv["kapilar"]["uygunlar"] if id(z["bolge"]) not in yazilan]
    if sv["icinde"]:
        b = sv["icinde"]
        s.append((b["ana"], "Fiyatın içinde olduğu bant " + araligi(b), b["neden"] + "; fiyat üstüne çıkarsa destek, altına inerse direnç olabilir", "zayif"))
    for k, ad in (("zayif_direnc", "Zayıf ara direnç "), ("zayif_destek", "Zayıf ara destek ")):
        if sv[k]:
            s.append((sv[k]["ana"], ad + araligi(sv[k]), sv[k]["neden"], "zayif"))
    for h in sv["hareketli"]:
        s.append((h["fiyat"], f"Hareketli {h['yon']} {_f(h['fiyat'])}", f"son {h['gun']} günün ortalaması", "hareketli"))
    s.append((a.fiyat, f"Fiyat {_f(a.fiyat)}", f"{_t(a.tarih)} kapanışı", "fiyat"))
    return sorted(s, key=lambda z: (-z[0], z[3] != "fiyat"))


SOZLUK = ("ATR: fiyatın bir günde olağan oynama miktarı. BOS: fiyatın gittiği yönde yeni bir tepe ya da dip kırması. "
          "CHoCH: fiyatın gidişe ters yönde ilk kırılması (yön değişiyor olabilir). OBV: yükselen günlerin hacmini ekleyip düşen "
          "günlerinkini çıkaran toplam. Ortanca: sıralanan sonuçların tam ortadaki değeri. Kez döndü: fiyat o seviyede yön değiştirdi, "
          "yukarı da aşağı da olabilir.")


def seviye_notlari(a):
    """Merdivende olmayan seviye bilgisi: yakında yoksa 'yok', uzaktakiler yalnız burada."""
    sv, n = a.seviyeler, []
    if not sv["direncler"]:
        n.append("Yakında belirgin direnç yok.")
    if not sv["destekler"]:
        n.append("Yakında belirgin destek yok.")
    # Metinde geçen her uzak seviye burada da durur: yukarı senaryonun ve alım yerinin hedefi dahil
    gosterilen = {id(b) for b in sv["direncler"] + sv["destekler"] + [sv["icinde"]] + [z["bolge"] for z in sv["kapilar"]["uygunlar"]] if b}
    aday = [sv["uzak_direnc"], sv["uzak_destek"]] + [b for b in sv["tum_ust"] if b["guclu"]][:2] + [
        z["hedef_bolge"] for z in (sv["kapilar"]["geri_cekilme"], sv["kapilar"]["kirilim"])]
    uz = {_f(b["ana"]): b["ana"] for b in aday if b and id(b) not in gosterilen}
    if a.karar["giris"] in ("BEKLE", "ŞARTLAR TAMAM") and a.risk["onerilen"] and a.risk["hedef"]:                # planda adı geçen zayıf ara dirençler de burada dursun
        yazili = {_f(z[0]) for z in merdiven(a)}
        ara = [_f(b["ana"]) for b in sv["tum_ust"] if not b["guclu"] and a.risk["giris"] < b["ana"] < a.risk["hedef"]
               and _f(b["ana"]) not in yazili]
        if ara:
            n.append(f"Giriş ile hedef arasında zayıf ara direnç: {', '.join(ara[:2])}.")
    if uz:
        n.append("Daha uzaktaki seviyeler (alım yeri olamaz, hedef ya da engel olabilir): "
                 + ", ".join(f"{m} ({_y(p / a.fiyat - 1, 0)})" for m, p in sorted(uz.items(), key=lambda z: -z[1])) + ".")
    return n


def son_olay_metni(a):
    import piyasa_yapisi as PY
    g, h = a.yapi["gunluk"]["son_olay"], a.yapi["haftalik"]["son_olay"]
    return [PY.olay_cumlesi(g), PY.olay_cumlesi(h)] if h else [PY.olay_cumlesi(g)]


def senaryolar(a):
    """İki senaryo: anlatımın yukarı ve aşağı cümleleri (aynı metin, tekrar hesap yok)."""
    return {"yukari": _am.yukari(a), "asagi": _am.asagi(a)}


def kanit_satiri(a):
    """Kanıt durumu ve açıklaması. Açıklama 'ölçülmedi' diyorsa durum sözü ayrıca yazılmaz (aynı bilgi yan yana iki kez)."""
    k = a.karar
    if k["kanit"] in k["plan_testi"]:
        return f"Kanıt: {k['plan_testi'][:1].lower()}{k['plan_testi'][1:]}"
    return f"Kanıt: {k['kanit']}. {k['plan_testi']}"


def ilk_bakis(a):
    """İlk bakış verisi (ekran ve test aynı yapıyı okur)."""
    k = a.karar
    return {"hisse": k["hisse"], "giris": k["giris"], "etiket": k.get("etiket"), "ozet": a.ozet, "kanit": k["kanit"],
            "alim": alim_satirlari(a), "merdiven": merdiven(a), "seviye_notu": seviye_notlari(a), "son_olay": son_olay_metni(a),
            "senaryo": senaryolar(a), "iptal": [k["iptal_kisa_metin"], k["iptal_uzun_metin"]], "plan_testi": k["plan_testi"],
            "sartlar": k["sartlar"], "sart_sayisi": k["sart_sayisi"], "beklenen": k.get("beklenen_metin"), "nedenler": k["nedenler"]}


def sart_metni(a, s, merd):
    """Şart satırı. Seviyenin dönüş günleri fiyat merdiveninde yazıyorsa burada ikinci kez yazılmaz."""
    for b in a.seviyeler["hepsi"]:
        if ", " + b["neden"] in s["metin"] and any(z[0] == b["ana"] and z[2].startswith(b["neden"]) for z in merd):
            return s["metin"].replace(", " + b["neden"], " (dönüş günleri fiyat merdiveninde)")
    if s["ad"] == "Seviye" and not s["tamam"] and "yakında dayanılacak" in s["metin"]:
        return "tutmuyor (nedeni fiyat merdiveninde)"
    if a.karar["giris"] == "UZAK DUR" and s["ad"] == "Kazanç / zarar" and s["tamam"]:
        return s["metin"] + "; yalnız hesap, alım nedeni değil"
    if a.karar["giris"] == "BEKLE" and s["ad"] == "Kazanç / zarar" and not s["tamam"]:
        if a.seviyeler["kapilar"]["geri_cekilme"]["kod"] == "dar":
            kp = a.seviyeler["kapilar"]                          # desteğin oranı kartta: burada öbür yönün ya da masrafsız hesabın oranı
            if kp["kirilim"]["net_ro"] is not None and kp["kirilim"]["bolge"]:
                return f"{_f(kp['kirilim']['bolge']['ust'])} aşılınca alınsa da masraf sonrası oran {_f(kp['kirilim']['net_ro'], 1)}, yetmiyor"
            return f"destekten alımda masraf hiç sayılmasa oran {_f(kp['geri_cekilme']['brut_ro'], 1)} olurdu"
        return s["metin"].replace("kazanç yeri dar: ", "")
    if s["ad"] == "Kazanç / zarar":                              # "yer dar" sözü yukarı senaryoda yazar
        return s["metin"].replace("kazanç yeri dar: ", "")
    if a.karar["giris"] == "UZAK DUR" and not s["tamam"]:                 # kartta yazan neden burada yinelenmez
        neden = " ".join(a.karar["nedenler"])
        if s["ad"] == "Yapı" and "tutunamayıp" in neden and "alçalıyor" not in neden:
            return "kartta yazan çıkış tutunamadığı için tutmuyor"
        if (s["ad"] == "Yapı" and "alçalıyor" in neden) or (
                s["ad"] in ("Piyasa", "Hisse gücü") and "Hisse endeksten zayıf" in neden):
            return "tutmuyor (nedeni kartta)"
    return s["metin"]


def _baslik(m):
    return f"<div style='font-size:.72rem;color:{GRI};margin-top:8px;letter-spacing:.04em'>{m}</div>"


def karar_karti_html(a):
    """Kaydırmadan görülecek kısım: iki karar, kanıt durumu, alım yeri, iptal (zarar kes)."""
    k = a.karar
    tamam = k["giris"] == "ŞARTLAR TAMAM"
    rozet = lambda ad, deg, renk: (f"<div style='flex:1;min-width:120px'><div style='font-size:.72rem;color:{GRI}'>{ad}</div>"
                                   f"<div style='font-size:1.25rem;font-weight:700;line-height:1.2;color:{renk}'>{_e(deg)}</div></div>")
    aciklama = k["plan_testi"]                                    # büyük yazı "ölçülmedi" diyorsa açıklama onu yinelemez
    if k["kanit"] in aciklama:
        aciklama = buyuk_bas(re.sub(r"^Bu [^;.]*ölçülmedi[;.] ", "", aciklama))
    kanit = (f"<div style='font-size:1.25rem;font-weight:700;color:{giris_rengi(k)}'>Kanıt: {_e(k['kanit'])}</div>" if tamam else "")
    alim = "".join(f"<div style='font-size:.88rem;color:{YAZI};line-height:1.35'><b>{_e(b)}:</b> {_e(m)}</div>" for b, m in alim_satirlari(a))
    neden = " ".join(k["nedenler"]) if k["giris"] in ("UZAK DUR", "VERİ YETERSİZ") else ""
    return (f"<div style='max-width:100%;overflow-wrap:anywhere' class='karar-karti'>"
            f"<div style='display:flex;gap:8px;flex-wrap:wrap'>{rozet(f"HİSSE ({_ay_sonu(a.guc.get('liste_tarihi'))})", k['hisse'], RENK.get(k['hisse'], YAZI))}"
            f"{rozet('GİRİŞ', k['giris'], giris_rengi(k))}</div>" + kanit
            + (f"<div style='font-size:.85rem;font-weight:600;color:#F59E0B'>{_e(k['etiket'])}</div>" if k.get("etiket") else "")
            + (f"<div style='font-size:.88rem;color:{YAZI}'>{_e(neden)}</div>" if neden else "")
            + _baslik("ALIM YERİ") + alim + _baslik("İPTAL (ELİNDE VARSA ZARAR KES)")
            + f"<div style='font-size:.95rem;color:#F59E0B;font-weight:600'>{_e(k['iptal_kisa_metin'])}</div>"
            f"<div style='font-size:.75rem;color:{GRI};margin-top:6px'>{_e(aciklama if tamam else kanit_satiri(a))} "
            f"{TAVSIYE_DEGIL}</div></div>")


def ayrinti_karti_html(a):
    """Kararın altındaki ayrıntı: 6 şart, ne oldu, iki senaryo, merdiven, son BOS/CHoCH, uzun vade."""
    ib, p = ilk_bakis(a), _am.parcalar(a)
    rk = {"direnc": "#F87171", "fiyat": "#F9FAFB", "destek": "#34D399", "zayif": GRI, "hareketli": GRI}
    sart = "".join(f"<div style='font-size:.85rem;color:{YAZI if s['tamam'] else GRI}'>{'✓' if s['tamam'] else '✗'} <b>{_e(s['ad'])}</b>: "
                   f"{_e(sart_metni(a, s, ib['merdiven']))}</div>" for s in ib["sartlar"])
    m = "".join(f"<div style='display:flex;justify-content:space-between;gap:8px;padding:2px 0;border-bottom:1px dashed #1F2937;"
                f"color:{rk[t]};font-size:{'.8rem' if t in ('zayif', 'hareketli') else '.92rem'};"
                f"font-weight:{700 if t == 'fiyat' else 400}'><span style='overflow-wrap:anywhere'>{_e(et)}</span>"
                f"<span style='font-size:.75rem;color:{GRI};text-align:right;overflow-wrap:anywhere'>{_e(ac)}</span></div>"
                for _, et, ac, t in ib["merdiven"])
    cum = lambda x, renk=YAZI: f"<div style='font-size:.88rem;color:{renk};margin-top:2px'>{_e(x)}</div>"
    yukari = p["yukari"]
    if a.karar["giris"] == "BEKLE" and any("yeri dar" in x for _, x in ib["alim"]):      # kart zaten "kazanç yeri dar" diyor
        yukari = yukari.split("; ")[0].rstrip(".") + "." if "dar." in yukari else yukari
        if any("sıradaki direnç" in x for _, x in ib["alim"]):                           # o direncin fiyatı da kartta
            yukari = re.sub(r"\) [\d.,]+ seviyesine gidebilir", ") kartta yazan sıradaki dirence gidebilir", yukari)
    return (f"<div style='max-width:100%;overflow-wrap:anywhere'>" + cum(p["ne_oldu"]) + cum(_am._guc(a, borsa=False)) + cum(p["zayif"])
            + _baslik("İKİ SENARYO") + cum("▲ " + yukari, "#34D399") + cum("▼ " + p["asagi"], "#F87171")
            + _baslik(f"6 ŞARTTAN {ib['sart_sayisi']} TANESİ TAMAM") + sart
            + _baslik("FİYAT MERDİVENİ") + m + "".join(cum(x, GRI) for x in ib["seviye_notu"])
            + _baslik("SON BOS / CHoCH (grafikte son yön kırılması)") + "".join(cum(x, "#D1D5DB") for x in ib["son_olay"])
            + _baslik("UZUN VADE") + cum(a.karar["iptal_uzun_metin"], "#F59E0B") + "</div>")


def koc_bolumleri(a):
    """Trader koçu: 6 bölüm. İlk bakışta yazılanı tekrar etmez; ayrıntı ve parçaları verir."""
    pz, g, sk, sv, ho, kr, rk = a.piyasa, a.guc, a.sektor, a.seviyeler, a.hacim, a.kurulum, a.risk
    gen = (f"BIST 50'de 50 günlük ortalama üstündeki hisse {_y(pz.get('genislik50'), 0, False)} (20 gün önce "
           f"{_y(pz.get('genislik50_20'), 0, False)}), 200 günlük üstündeki {_y(pz.get('genislik200'), 0, False)} (20 gün önce "
           f"{_y(pz.get('genislik200_20'), 0, False)}); endeks oynaklığı {pz.get('oynaklik_ad', 'veri yok')}.")
    def rol(b):
        gun = _t(b["asildi_tarih"]) if b.get("asildi_tarih") is not None else None
        al, us = _f(b["alt"]), _f(b["ust"])                  # seviye bir bant olabilir: cümle bandın hangi ucu olduğunu söyler
        if b["rol"] == "destek":
            return (f"fiyat {gun} günü {us} üstüne çıktı, " if gun else "fiyat ") + f"geri geldiğinde {al} altında günlük kapanış yapmadı: destek olarak çalışıyor"
        if b["rol"] == "direnç":
            return (f"fiyat {gun} günü {al} altına indi, " if gun else "fiyat ") + f"geri geldiğinde {us} üstünde günlük kapanış yapmadı: direnç olarak çalışıyor"
        if gun and b["ust"] < a.fiyat:
            return f"fiyat {gun} günü {us} üstüne çıktı, o günden beri geri gelmedi"
        if gun:
            return f"fiyat {gun} günü {al} altına indi, o günden beri geri gelmedi"
        return "bugünkü yönden denenmesi bekleniyor"
    seviye = [f"{_f(b['ana'])}: {rol(b)}" for b in sv["direncler"][::-1] + sv["destekler"]]
    if not sv["direncler"]:
        seviye.insert(0, f"Yukarıda {_f(a.fiyat + sv['sinir'])} fiyatına kadar bakıldı, güçlü direnç yok")
    if not sv["destekler"]:
        seviye.append(f"Aşağıda {_f(a.fiyat - sv['sinir'])} fiyatına kadar bakıldı, güçlü destek yok")
    seviye.append("Her seviye, fiyatın gerçekten döndüğü yerdir (sonraki 5 günde en az bir günlük olağan hareket kadar ters yöne "
                  "gitti); dönüş günleri grafikte noktayla işaretli")
    uy = " ".join(u["metin"] for u in a.uyarilar) or "Uyarı yok. Bakılanlar: başarısız kırılım, güçlü seviyede tutunamama, aşağı kırılım geri testi, hacim uyumsuzluğu."
    risk_m = ("Bu kararla alım planı yazılmaz." if a.karar["giris"] == "UZAK DUR" else
              "Veri yetersiz: alım planı hesaplanmadı." if a.karar["giris"] == "VERİ YETERSİZ" else
              ("Yalnız izleme hesabı. " if rk["onerilen"] and pz.get("isik") == "kirmizi" else "")
              + (re.sub(r"Arada zayıf ara direnç var: .*?\. ", "", rk["metin"])           # merdiven notunda yazıyor
                 if any("Giriş ile hedef arasında" in x for x in seviye_notlari(a)) else rk["metin"]))
    iki_zk = ("Yeni alımın zarar kesi bundan farklı olabilir: iptal, elindeki hissede görünümün bozulduğu yerdir; yeni alımınki, "
              "alınacağı fiyata göre ayrıca hesaplanır. " if any("zarar kes" in m for _, m in alim_satirlari(a))
              and {z["zarar_kes"] for z in sv["kapilar"]["uygunlar"]} != {a.karar["iptal_kisa"]} else "")
    o = kr["kirilim"]
    durum = ("Bugün oluşmuş bir alım durumu yok." if kr["tur"] == "yok" else f"Bugünkü durumun adı: {kr['ad']}"
             + (f" ({_t(o['tarih'])} günü {_f(o['seviye'])} üstünde kapandı"
                + ("; arada altına indi, bugün yeniden üstünde" if o.get("arada_dondu") and o["gecerli"] else
                   "; bugün gün içinde bu fiyata yaklaştı" if kr["tur"] == "geri_test" else "") + ")"
                if o and not (kr["tur"] == "basarisiz_kirilim" and "Başarısız yukarı kırılım" in uy) else "") + ".")     # günü 5. bölümde
    return [
        {"baslik": "1. Piyasa", "metin": f"{pz['trend_metin']} {gen}"},
        {"baslik": "2. Hisse gücü ve sektör", "metin": f"{g['metin']} {sk['metin']}"},
        {"baslik": "3. Yapı (tepe ve diplerin yönü)", "metin": f"{a.yapi['gunluk']['metin']} {a.yapi['haftalik']['metin']}"},
        {"baslik": "4. Seviyeler", "metin": ". ".join(seviye) + "."},
        {"baslik": "5. Hacim, oynaklık ve uyarılar", "metin": f"{ho['metin']} {uy}"},
        {"baslik": "6. Kurulum, risk ve benzer durumlar",
         "metin": f"{durum} Kısa vade iptalinin ({_f(a.karar['iptal_kisa'])}) yeri: {a.karar['iptal_kisa_neden']}. {iki_zk}{risk_m} {a.benzer['metin']} Bağlam: {a.baglam['metin']}"},
        {"baslik": "Kısaltmalar", "metin": SOZLUK},
    ]


def grafik_cizgileri(a):
    """tv_grafik ek_cizgi: [(fiyat, etiket, renk)] — her seviye TEK ince çizgi (dönüş günleri: donus_noktalari). + yapı olayları."""
    sv, k = a.seviyeler, a.karar
    out = [(b["ana"], "DİRENÇ", "neg") for b in sv["direncler"]] + [(b["ana"], "DESTEK", "poz") for b in sv["destekler"]]
    out.append((k["iptal_kisa"], "İPTAL", "turuncu"))
    if k["giris"] in ("BEKLE", "ŞARTLAR TAMAM"):
        out += [(z["giris"], "ALIM YERİ (geri çekilme)" if z["ad"] == "geri_cekilme" else "ALIM YERİ (kırılım)", "ai")
                for z in sv["kapilar"]["uygunlar"]]
    return out, a.yapi["grafik"]


def donus_noktalari(a):
    """Grafikte işaretlenecek dönüş günleri: [(tarih, fiyat, 'tepe'|'dip', renk anahtarı)] — yalnız gösterilen ana seviyeler."""
    sv = a.seviyeler
    return [(z["tarih"], z["fiyat"], z["tur"], rk) for liste, rk in ((sv["direncler"], "neg"), (sv["destekler"], "poz"))
            for b in liste for z in b["uyeler"]]


def donus_yazisi(a):
    """Grafiğin altındaki açıklama: her ana seviyenin bütün dönüş günleri."""
    sv = a.seviyeler
    return [f"{_f(b['ana'])} ({', '.join(f'{t:%d.%m}' for t in b['tarihler'])})" for b in sv["direncler"][::-1] + sv["destekler"]]


def al_listesi_satiri(sembol, d, olcum=None):
    """Hisse Bugün'deki AL listesindeyse (al_sinyali.py, ayrı kural) tek satır: etiket ve kanıt durumu. Değilse None."""
    z = next((z for z in (d or {}).get("sinyal") or [] if z.get("sembol") == sembol and str(z.get("etiket", "")).startswith("AL")), None)
    if z is None:
        return None
    import al_sinyali as S
    onay = z["etiket"] == S.ONAYLI
    return (f"Bugün sayfasındaki AL listesinde de var: {z['etiket']} ({S.AD[z['kod']]}, {_t(d['veri_gunu'])} kapanışı). Bu ayrı bir kuraldır; "
            + ("testi ve canlı denemeyi geçti." if onay else "kanıt durumu: henüz kanıtlanmadı, deneme aşamasında."))


def telegram_metni(a):
    k = a.karar
    al = [f"{b}: {m}" for b, m in alim_satirlari(a)]
    return "\n".join([f"{a.sembol.replace('.IS', '')} {_f(a.fiyat)} ({_t(a.tarih)})",
                      f"Hisse: {k['hisse']} · Giriş: {k['giris']}" + (f" · {k['etiket']}" if k.get("etiket") else ""),
                      kanit_satiri(a), "Alım yeri:"] + al + [k["iptal_kisa_metin"], k["iptal_uzun_metin"], TAVSIYE_DEGIL])


def pdf_bolumu(a):
    """PDF / kurumsal rapor için düz metin bölümü."""
    satir = [f"ANALİZ MOTORU — {a.sembol} {_t(a.tarih)}", telegram_metni(a), "", "Anlatım:"]
    satir += [f"{i + 1}. {c}" for i, c in enumerate(a.anlatim)]
    satir += ["", "Seviyeler:"] + [f"- {et}: {ac}" for _, et, ac, _ in merdiven(a)] + seviye_notlari(a)
    satir += ["", "Trader koçu:"] + [f"{b['baslik']}: {b['metin']}" for b in koc_bolumleri(a)]
    return "\n".join(satir)


def cikti_fiyatlari(metin):
    """Bir metindeki bütün sayılar (kuruşlu fiyatlar) — çelişki kilidi ve testler için."""
    import re
    return {float(x.replace(".", "").replace(",", ".")) for x in re.findall(r"\d{1,3}(?:\.\d{3})*,\d{2}(?!\d)", metin)}


def celiski(a):
    """Canlı çelişki kilidi: ekrana basmadan önce Telegram, PDF, grafik ve kart aynı kararı ve fiyatları taşıyor mu?
    Dönüş: sorun listesi (boşsa temiz)."""
    k, kp, s = a.karar, a.seviyeler["kapilar"], []
    ciktilar = {"Telegram": telegram_metni(a), "PDF": pdf_bolumu(a), "kart": karar_karti_html(a)}
    for ad, m in ciktilar.items():
        if k["giris"] not in m or k["hisse"] not in m:
            s.append(f"{ad}: karar farklı")
        if _f(k["iptal_kisa"]) not in m:
            s.append(f"{ad}: iptal fiyatı farklı")
        if k["giris"] in ("BEKLE", "ŞARTLAR TAMAM"):
            s += [f"{ad}: alım yeri fiyatı eksik" for z in kp["uygunlar"] if _f(z["zarar_kes"]) not in m]
    cz = [p for p, _, _ in grafik_cizgileri(a)[0]]
    if k["iptal_kisa"] not in cz or any(b["ana"] not in cz for b in a.seviyeler["destekler"] + a.seviyeler["direncler"]):
        s.append("grafik: seviye eksik")
    if not k["iptal_kisa"] < a.fiyat or (k["iptal_uzun"] is not None and k["iptal_uzun"] > k["iptal_kisa"] + 1e-9):
        s.append("iptal fiyatları sırası bozuk")
    if k["giris"] == "ŞARTLAR TAMAM" and (k["sart_sayisi"] != 6 or a.piyasa.get("isik") == "kirmizi"):
        s.append("karar şartlarla uyuşmuyor")
    if any(z["net_ro"] < RO_MIN for z in kp["uygunlar"]):
        s.append("kazanç/zarar oranı yetersiz alım yeri")
    return s


CELISKI_KAYDI = Path(__file__).resolve().parent / "olcum" / "sonuclar" / "celiski_kaydi.jsonl"


def celiski_kaydet(a, sorun, yol=None):
    """Bulunan çelişkiyi dosyaya ekler (yalnız satır ekler). Dosya yazılamazsa ekran yine uyarıyı gösterir."""
    try:
        with open(yol or CELISKI_KAYDI, "a", encoding="utf-8") as f:
            f.write(json.dumps({"sembol": a.sembol, "gun": str(a.tarih)[:10], "karar": a.karar["giris"], "neden": sorun},
                               ensure_ascii=False) + "\n")
    except OSError:
        pass


def liste_celiskisi(a, z):
    """Hisse sayfası ile BIST 50 listesi (Bugün / tarayıcı; motor_liste satırı) aynı gün için aynı şeyi mi söylüyor?
    z yoksa ya da başka günün kaydıysa kıyas yapılmaz. Dönüş: sorun listesi."""
    if not z or z.get("gun") != f"{a.tarih:%Y-%m-%d}":
        return []
    import motor_liste as ML
    b, s = ML.satir(a), []
    for alan, ad in (("giris", "giriş kararı"), ("hisse", "hisse gücü"), ("iptal", "iptal fiyatı")):
        if b[alan] != z.get(alan):
            s.append(f"Bugün listesinde {ad} {z.get(alan)}, burada {b[alan]}")
    f = lambda q: [(k["ad"], k["giris"], k["zarar_kes"], k["hedef"]) for k in q]
    if f(b["alim"]) != f(z.get("alim") or []):
        s.append("Bugün listesindeki alım yeri farklı")
    return s


def kendi_plani(a, giris, zarar_kes, hedef, sermaye=None, risk_orani=None, bist=True):
    """Kullanıcının planını motorun aynı kurallarıyla değerlendirir. Dönüş: {uygun, maddeler [(ok, metin)], ro (net), lot}."""
    sermaye = sermaye or a.risk["sermaye"]
    risk_orani = risk_orani or a.risk["risk_orani"]
    m = []
    if not (giris and zarar_kes and hedef) or zarar_kes >= giris or hedef <= giris:
        return {"uygun": False, "maddeler": [(False, "Giriş > zarar kes ve hedef > giriş olmalı.")], "ro": None, "lot": 0}
    for ad, p in (("Giriş", giris), ("Zarar kes", zarar_kes), ("Hedef", hedef)):
        adim = fiyat_adimi(p, bist)
        ok = abs(round(p / adim) * adim - p) < 1e-6
        m.append((ok, f"{ad} {_f(p)}: fiyat adımı {_f(adim)} ile {'uyumlu' if ok else 'uyumsuz, en yakın ' + _f(yuvarla(p, bist))}."))
    r = giris - zarar_kes
    m.append((r >= ZK_MIN_ATR * a.atr - 1e-9, f"Zarar kes girişten {_f(r / a.atr, 1)} ATR uzak (en az 1 ATR; ATR: bir günlük olağan hareket)."))
    ro = net_ro(giris, zarar_kes, hedef, bist)
    m.append((ro >= RO_MIN, f"Masraf sonrası kazanç/zarar oranı {_f(ro, 1)} (en az 1,5)."))
    engel = next((b for b in a.seviyeler["tum_ust"] if giris < b["alt"] < hedef and b["guclu"]), None)
    if engel:
        ro_ilk = net_ro(giris, zarar_kes, engel["alt"], bist)
        m.append((ro_ilk >= RO_MIN, f"Hedefe giderken {araligi(engel)} direnci aşılmalı; oraya kadar oran {_f(ro_ilk, 1)}."))
    m.append((a.piyasa.get("isik") in ("yesil", "sari"), f"Piyasa ışığı {a.piyasa.get('isik_ad')}."))
    destek = next((b for b in a.seviyeler["tum_alt"] if b["guclu"] and b["alt"] < giris), None)
    if destek:
        alti = zarar_kes < destek["alt"]
        m.append((alti, f"Zarar kes en yakın güçlü desteğin ({araligi(destek)}) "
                        f"{'altında' if alti else 'üstünde: destek çalışmadan zarar kes çalışabilir'}."))
    lot = int(math.floor(sermaye * risk_orani / r))
    taban = yuvarla(a.fiyat * (1 - GUNLUK_LIMIT), bist, 1)
    m.append((True, f"{_f(sermaye, 0)} TL ve %{risk_orani * 100:.1f} riskle {lot} lot; taban ({_f(taban)}) riski "
                    f"{_f((giris - taban) * lot, 0)} TL."))
    return {"uygun": all(ok for ok, _ in m), "maddeler": m, "ro": ro, "lot": lot}



# ---------------------------------------------------------------- kısa vade (tepki_motoru) ve 10 üzerinden teknik puan
def teknik_puan(a):
    """10 üzerinden teknik görünüm puanı ve 5 alt puan. Formül açık; ölçülmüş bir kazanma olasılığı DEĞİLDİR."""
    kv = a.kisa_vade or {}
    yon = {"yukselis": 1.0, "yatay": 0.5, "dusus": 0.0}
    yg, yh = (yon.get(a.yapi[v]["yon"], 0.5) for v in ("gunluk", "haftalik"))
    ort = a.seviyeler.get("ortalama", {})
    ustte200 = ort.get(200) is not None and a.fiyat > ort[200]
    trend = round(yg + yh + (1.0 if ustte200 else 0.0), 1)                                   # 0-3
    guc = round(2 * float(a.guc.get("puan") or 0) / 100, 1)                                 # 0-2
    alt = [b for b in (kv.get("bolgeler") or {}).get("alt", []) if b["uzaklik_atr"] <= 2]
    arac = max((b["arac_sayisi"] for b in alt), default=0)
    zemin = 2.0 if arac >= 4 else 1.0 if arac >= 3 else 0.0                                 # 0-2
    ho = a.hacim.get("hacim_orani") or 0
    hacim = 1.0 if (ho >= 1.2 and a.gun["degisim"] >= 0) else 0.5 if ho >= 0.8 else 0.0    # 0-1
    ro = max(((p.get("net_ro2") or p.get("net_ro") or 0) for p in kv.get("planlar", [])), default=0)
    getiri = 2.0 if ro >= 2 else 1.0 if ro >= 1.5 else 0.0                                  # 0-2
    piyasa_eksi = 1.0 if a.piyasa.get("isik") == "kirmizi" else 0.0
    toplam = max(0.0, min(10.0, trend + guc + zemin + hacim + getiri - piyasa_eksi))
    return {"toplam": round(toplam, 1), "parcalar": [
        ("Trend", trend, 3, f"günlük {a.yapi['gunluk']['yon_ad']}, haftalık {a.yapi['haftalik']['yon_ad']}, "
                            f"fiyat 200 günlük ortalamanın {'üstünde' if ustte200 else 'altında'}"),
        ("Hisse gücü", guc, 2, f"endekse göre güç {int(a.guc.get('puan') or 0)}/100"),
        ("Altındaki zemin", zemin, 2, f"en yakın tepki yerinde {arac} araç çakışıyor" if arac else "yakında güçlü tepki yeri yok"),
        ("Hacim", hacim, 1, f"bugün hacim ortalamanın {_f(ho, 1)} katı"),
        ("Kazanç/zarar", getiri, 2, f"en iyi kısa vade planında oran {_f(ro, 1)}" if ro else "uygun plan yok")],
        "ceza": ("Borsa zayıf (BIST100 200 günlük ortalamanın altında): -1" if piyasa_eksi else ""),
        "not": "Teknik görünüm puanıdır; geçmişte ölçülmüş kazanma olasılığı değildir."}


def koc_kisa(a):
    """Trader koçu, 5 satır: ne oluyor, nereden tepki gelir, nerede alınır, nerede çıkılır, şimdi ne yapılır."""
    kv, k = a.kisa_vade or {}, a.karar
    bz = kv.get("bolgeler") or {}
    alt = next((b for b in bz.get("alt", []) if b["guclu"]), None)
    pl = {p["kod"]: p for p in kv.get("planlar", [])}
    sk = kv.get("sikisma")
    ne = (sk["metin"] if sk else _am.tek_cumle(a)) if hasattr(_am, "tek_cumle") else a.ozet
    tepki = (f"{_f(alt['alt'])}–{_f(alt['ust'])} (fiyattan %{_f(alt['uzaklik_yuzde'], 1)} aşağıda). Burada {alt['arac_sayisi']} ayrı "
             f"araç üst üste geliyor: {alt['neden']}." if alt else "Fiyatın yakınında güçlü bir tepki yeri yok.")
    al = []
    if "tetik" in pl:
        p = pl["tetik"]
        al.append(f"Yukarıda: günlük kapanış {_f(p['giris'])} üstünde ve hacim yüksekse")
    if "tepki" in pl:
        p = pl["tepki"]
        al.append(f"Aşağıda: {_f(p['bolge']['alt'])}–{_f(p['bolge']['ust'])} arasına inip {_f(p['giris'])} üstünde yeşil kapanırsa")
    cik = [f"{'Kırılım' if c == 'tetik' else 'Tepki'} alımında zarar kes {_f(p['zarar_kes'])}, hedef {_f(p['hedef1'])} sonra {_f(p['hedef2'])}"
           for c, p in pl.items()]
    simdi = ("Borsa zayıf: seviyeleri izle, alım yapma ya da yarım lotla gir." if a.piyasa.get("isik") == "kirmizi" else
             "Şart oluşmadan alma; şart oluşursa ertesi gün açılışta gir, zarar kesi hemen koy.")
    if k["giris"] == "UZAK DUR":
        simdi = "Uzak dur: yapı bozuk, bu hissede şu an alım aranmaz."
    return [("Ne oluyor", ne), ("Nereden tepki gelir", tepki),
            ("Nerede alınır", "; ".join(al) + "." if al else "Şu an yakında alım yeri yok."),
            ("Nerede çıkılır", "; ".join(cik) + f". Elindeysen: {k['iptal_kisa_metin']}" if cik else k["iptal_kisa_metin"]),
            ("Şimdi ne yapılır", simdi)]


def kisa_vade_html(a):
    """Kısa vade (1-10 gün) ve uzun vade kutuları + 10 üzerinden puan. Karar kartından ayrı (kartın sayıları değişmez)."""
    kv = a.kisa_vade or {}
    if not kv or kv.get("hata"):
        return f"<div style='color:{GRI};font-size:.8rem'>Kısa vade hesaplanamadı{(': ' + _e(kv['hata'])) if kv.get('hata') else ''}.</div>"
    tp = teknik_puan(a)
    renk = "#10B981" if tp["toplam"] >= 7 else "#F59E0B" if tp["toplam"] >= 4 else "#EF4444"
    puan = (f"<div style='display:flex;align-items:baseline;gap:8px'><div style='font-size:1.6rem;font-weight:800;color:{renk}'>"
            f"{_f(tp['toplam'], 1)}/10</div><div style='font-size:.78rem;color:{GRI}'>teknik görünüm puanı</div></div>"
            + "".join(f"<div style='font-size:.8rem;color:{YAZI}'>{_e(ad)}: <b>{_f(p, 1)}/{m}</b> <span style='color:{GRI}'>· {_e(n)}</span></div>"
                      for ad, p, m, n in tp["parcalar"])
            + (f"<div style='font-size:.8rem;color:#F87171'>{_e(tp['ceza'])}</div>" if tp["ceza"] else "")
            + f"<div style='font-size:.72rem;color:{GRI}'>{_e(tp['not'])}</div>")
    pl = ""
    for p in kv.get("planlar", []):
        uy = "#10B981" if p["uygun"] else GRI
        pl += (f"<div style='border-left:3px solid {uy};padding-left:8px;margin-top:6px'>"
               f"<div style='font-weight:700;color:{YAZI};font-size:.9rem'>{_e(p['ad'])}</div>"
               f"<div style='font-size:.85rem;color:{YAZI}'>{_e(p['sart'])}.</div>"
               f"<div style='font-size:.85rem;color:{YAZI}'>Giriş <b>{_f(p['giris'])}</b> · zarar kes <b style='color:#F87171'>{_f(p['zarar_kes'])}</b>"
               f" · hedef <b style='color:#34D399'>{_f(p['hedef1'])}</b> sonra <b style='color:#34D399'>{_f(p['hedef2'])}</b></div>"
               f"<div style='font-size:.78rem;color:{GRI}'>{_e(p['uzaklik'])} {_e(p['neden'])}"
               + ("" if p["uygun"] else " Kazanç yeri dar: almaya değmez.") + f" Durum: {_e(p['etiket'])}.</div></div>")
    if not pl:
        pl = f"<div style='font-size:.85rem;color:{YAZI}'>Fiyatın yakınında kısa vade için güçlü tepki yeri ya da tetik yok: beklemek en iyisi.</div>"
    bz = kv["bolgeler"]
    tep = "".join(f"<div style='font-size:.82rem;color:#34D399'>{_f(b['alt'])}–{_f(b['ust'])} "
                  f"<span style='color:{GRI}'>(%{_f(b['uzaklik_yuzde'], 1)} aşağıda · {b['arac_sayisi']} araç: {_e(b['neden'])})</span></div>"
                  for b in bz["alt"][:3])
    yh = a.yapi["haftalik"]
    uzun = (f"<div style='font-size:.85rem;color:{YAZI}'>{_e(yh['metin'])}</div>"
            f"<div style='font-size:.85rem;color:#F59E0B'>{_e(a.karar['iptal_uzun_metin'])}</div>")
    koc = "".join(f"<div style='font-size:.85rem;color:{YAZI};margin-top:2px'><b>{_e(b)}:</b> {_e(m)}</div>" for b, m in koc_kisa(a))
    return (f"<div style='max-width:100%;overflow-wrap:anywhere'>" + puan
            + _baslik("KISA VADE (1-10 GÜN)") + pl + _baslik("TEPKİ YERLERİ (ALICININ ÇIKABİLECEĞİ YERLER)") + tep
            + _baslik("UZUN VADE (HAFTALAR-AYLAR)") + uzun + _baslik("KOÇ (5 SATIR)") + koc
            + f"<div style='font-size:.72rem;color:{GRI};margin-top:6px'>Kısa vade kurulumları geçmiş veride ölçüldü; avantaj kanıtlanamadığı "
              f"sürece 'gözlem' yazar, AL sinyali değildir. {TAVSIYE_DEGIL}</div></div>")


def tepki_cizgileri(a):
    """Grafik için tepki bantlarının üst kenarı ve tetik: [(fiyat, etiket, renk)]. grafik_cizgileri'nden ayrı tutulur."""
    kv = a.kisa_vade or {}
    out = [(b["ust"], f"TEPKİ ({b['arac_sayisi']})", "poz") for b in (kv.get("bolgeler") or {}).get("alt", []) if b["guclu"]][:2]
    out += [(p["giris"], "TETİK", "ai") for p in kv.get("planlar", []) if p["kod"] == "tetik"]
    return out
