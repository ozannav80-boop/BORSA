"""Analist yorumu: motorun nesnesini konuşma diline çevirir. Hesap yapmaz, nesnede olmayan fiyat ya da yüzde yazamaz.

kisa(a): 40-55 kelime, yaklaşık 20 saniye. ayrinti(a): 16 başlık; her başlığın altında dayandığı ölçüler durur.
Cümleler rejime, en çarpıcı bulguya ve fiyatın yerine göre seçilir. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

from kurum.bicim import bolge, f, s, y
from kurum.motor import AILE
from kurum.yapi import AD as YAPI_AD
from kurum.zaman import AD as DILIM_AD

YON = {1: "yukarı", 0: "kararsız", -1: "aşağı"}


def _durum(a: dict) -> str:
    """Açılış cümlesi: koşul + o hissede bunu en iyi gösteren ölçü (ortalamaya uzaklık, süre, tepe-dip düzeni)."""
    n, k, o, t, yp, sv = a["ad"], a["rejim"]["kod"], a["okuma"], a["trend"], a["yapi"]["gunluk"]["yapi"], a["seviyeler"]
    u, yas, ust50 = o["fiyat"] / o["ort"]["S200"] - 1, t["yas"], t["yas_yon"] > 0
    e = a["yapi"]["gunluk"]["son"]
    zirve = a["fiyat"] / float(a["x"]["High"].tail(60).max()) - 1
    if k == "guclu_yukselis":
        return f"{n} {yas} gündür 50 günlük ortalamasının üstünde; kontrol alıcılarda." if ust50 and yas >= 20 else f"{n} güçlü yükseliyor, dipleri de yukarı taşıyor." if yp == "yukselis" else f"{n} güçlü bir yükselişte, kontrol alıcılarda."
    if k == "zayif_yukselis":
        return f"{n} uzun vadede yukarı yönlü ama son tepeleri alçalıyor." if yp == "dusus" else f"{n} yukarı yönlü ama hareket henüz güç toplamış değil."
    if k == "guclu_dusus":
        return (f"{n} sert düşmüş: 200 günlük ortalamasının {y(-u)} altında." if u <= -.2 else f"{n} {yas} gündür 50 günlük ortalamasının altında, satıcılar baskın." if not ust50 and yas >= 25
                else f"{n} düşüşte; her yeni tepe öncekinden alçak kalıyor." if yp == "dusus" else f"{n} düşüşte ve satıcılar hâlâ baskın.")
    if k == "zayif_dusus":
        return f"{n} hâlâ düşüş yönünde ama son dipleri yükseliyor." if yp == "yukselis" and not (e and e["yon"] < 0 and e["gecerli"]) else f"{n} düşüş eğiliminde, yalnız satışın hızı kesilmiş."
    if k == "yukari_aday":
        return f"{n} toparlanıyor, dipleri yükseliyor; uzun vadeli yönü ise henüz yukarı dönmedi."
    if k == "asagi_aday":
        return f"{n} zayıflıyor, tepeleri alçalıyor; uzun vadeli yönü henüz tam bozulmadı."
    if k == "yatay":
        ds, dr = (next((b for b in sv[q] if b["sinif"] >= 1), None) for q in ("destek", "direnc"))
        return f"{n} {f(ds['alt'])} ile {f(dr['ust'])} arasında gidip geliyor, yön seçmiş değil." if ds and dr and dr["ust"] / ds["alt"] < 1.3 else f"{n} net bir yön seçmiş değil."
    if k == "sikisma":
        return f"{n} {a['oynaklik']['sikisma_gun']} gündür dar bir alanda sıkışıyor; sert hareket gelebilir ama yönü belli değil."
    return {"genisleme": f"{n} olağanın çok üstünde sert hareket ediyor; böyle günlerde acele pahalıya gelir.", "donus": f"{n} yön değiştirmeye çalışıyor; ana yöne ters ilk kırılım geldi.",
            "duzeltme": f"{n} uzun vadeli yükselişini koruyor, zirvesinden {y(-zirve)} geride dinleniyor." if zirve <= -.03 else f"{n} uzun vadeli yükselişini koruyor, şu an dinleniyor.",
            "tepki": f"{n} toparlanıyor ama hâlâ 200 günlük ortalamasının {y(-u)} altında." if u <= -.02 else f"{n} toparlanıyor ama uzun vadeli düşüş henüz bitmiş değil."}[k]


def _carpici(a: dict) -> list[str]:
    """O gün söylenmeye değer bulgular, en önemlisi başta. İlki yazılır; yorum kısa kaldıysa sıradakiler eklenir."""
    out: list[str] = []
    o, g, h, e = a["okuma"], a["goreli"], a["hacim"], a["yapi"]["gunluk"]["son"]
    uy = a["momentum"]["uyumsuzluk"]
    if e and e["gun_once"] <= 3 and e["gecerli"]:
        hc = " Hacim de destekliyor." if (e["hacim"] or 0) >= 1.2 else " Ama hacim zayıf kaldı." if e["hacim"] and e["hacim"] < .9 else ""
        out.append(f"{f(e['seviye'])} seviyesini {'yukarı' if e['yon'] > 0 else 'aşağı'} kırdı.{hc}")
    if e and e["basarisiz"] and e["gun_once"] <= 10:
        out.append(f"{f(e['seviye'])} kırılımı tutmadı, fiyat geri döndü.")
    if o["uzama"] > 2.5:
        out.append("Fiyat kısa sürede çok uzaklaştı; buradan kovalamak riskli.")
    if uy and not uy["gizli"] and uy["yon"] * (o["ana"] or o["kisa"]) < 0:
        out.append("Son hareket öncekinden daha güçsüz, yorulma var." if uy["yon"] < 0 else "Satış öncekinden daha güçsüz, baskı azalıyor.")
    if g["var"] and g["fark"][60] >= .08:
        out.append("Buna karşın son üç ayda endeksten güçlü kaldı." if o["ana"] < 0 else "Son üç ayda endeksten belirgin güçlü.")
    if g["var"] and g["fark"][60] <= -.08:
        out.append("Ama son üç ayda endeksin gerisinde kaldı." if o["ana"] > 0 else "Son üç ayda endeksin de gerisinde.")
    if h["var"] and h["oy"] <= -.35:
        out.append("Hacim satış günlerinde daha yüksek.")
    if h["var"] and h["oy"] >= .35:
        out.append("Tek olumlu işaret, alış günlerinde hacmin daha yüksek olması." if o["ana"] < 0 else "Hacim alış günlerinde daha yüksek.")
    if h["var"] and h["bugun"] and h["bugun"] < .7:
        out.append("Bugün hacim düşüktü; hareketin arkasında kalabalık yok.")
    if a["mum"] and a["mum"]["yon"]:
        out.append(f"Son mum {a['mum']['ad']}: {a['mum']['anlam']}.")
    if a["genislik"]:
        d, yk = a["genislik"]["durum"], o["ana"] > 0
        out.append("Piyasanın geneli karışık." if d == "karışık" else ("Piyasanın geneli de güçlü." if yk else "Üstelik piyasanın geneli güçlüyken geride.") if d == "geniş katılım" else "Piyasanın geneli ise zayıf." if yk else "Piyasanın geneli de zayıf.")
    if 20 in a["bant"]:
        out.append(f"Yirmi günlük olağan hareket alanı {f(sn_fiyat(a['bant'][20][0]))}–{f(sn_fiyat(a['bant'][20][1]))}.")
    return out


def _durus(a: dict) -> str:
    k, o, sn = a["karar"], a["okuma"], a["senaryo"]
    if k["karar"] == "AL":
        p = sn["cekilme"]
        ks = f"stop {f(p['stop'])}, ilk hedef {f(p['h1'])}"
        return f"Alım kuralının şartları bugün tamam: {ks}." if k["kanitli"] else f"Alım yeri çalıştı ({ks}) ama bu kural geçmişte kazandırmadı; yalnız gözlem."
    if k["karar"] == "UZAK DUR":
        ge = a["gecersizlik"]
        if k["neden"].startswith("hisse"):
            return "Yeni alım için uygun değil; geçen ay sonunda BIST 50'nin en zayıf üçte birindeydi."
        return "Yeni alım için erken" + (f"; görüşüm {f(ge['fiyat'])} üstünde kapanışla değişir." if ge and ge["yon"] > 0 else "; önce hissenin güçlenmesi gerekir.")
    e = k["eksik"][0] if k.get("eksik") else ""
    if "uzaklaştı" in e:
        return "Kovalamadan geri çekilmeyi beklemek daha sağlıklı."
    if sn["cekilme"] and sn["cekilme"]["uygun"] and sn["cekilme"]["yakin"]:
        return "Şimdilik acele etmeden alım yerini beklemek daha mantıklı."
    if "güçlü üçte birde" in " ".join(k.get("eksik") or []) and o["ana"] > 0 and not sn["cekilme"]:
        return "Yönü iyi ama BIST 50'nin en güçlüleri arasında değil; beklemek daha mantıklı."
    return "Şimdilik kırılım onayını beklemek daha mantıklı." if sn["kirilim"] else "Şimdilik beklemek daha mantıklı."


def sn_fiyat(v: float) -> float:
    from kurum.veri_motoru import adima_yuvarla
    return adima_yuvarla(v)


def _kelime(m: str) -> int:
    return len([w for w in m.split() if any(c.isalnum() for c in w)])


def kisa(a: dict) -> str:
    """Zorunlu: durum, yukarı, aşağı, duruş. Yer kaldıkça: çarpıcı bulgu, geri çekilme yeri, engelin yakınlığı."""
    if not a["gecerli"]:
        return f"{a['ad']} için güvenilir yorum yapamıyorum: {a['karar']['neden']}"
    sn, sv, at, fy = a["senaryo"], a["seviyeler"], a["okuma"]["atr"], a["fiyat"]
    kr, ck, asg = sn["kirilim"], sn["cekilme"], sn["asagi"]
    uzak = kr and kr["uzaklik"] > .12
    yuk = f"Yukarıdaki ilk ciddi direnç {f(kr['tetik'])}, bugünkü fiyata uzak ({y(kr['uzaklik'], 0, True)})." if uzak else f"{f(kr['tetik'])} üstünde hacimli kapanış gelirse {f(kr['h1'])} gündeme gelir." if kr else "Üstte yakın bir direnç yok; yükseliş sürerse önü açık."
    asa = None
    if asg:
        asa = f"{f(asg['kayip'])} altında kapanış ilk uyarı olur, sonraki destek {f(asg['sonraki']['ust'])}." if asg["uyari"] else f"{f(asg['kayip'])} altında kapanış olursa {f(asg['sonraki']['ust'])} desteğine kadar çekilebilir." if asg["sonraki"] else f"{f(asg['kayip'])} altında kapanış olursa altta yakın destek yok, risk büyür."
    parca = {"durum": _durum(a), "carpici": None, "yer": None, "yukari": yuk, "alim": None, "asagi": asa, "durus": _durus(a)}
    ck_ok = ck and ck["uygun"] and ck["yakin"] and a["okuma"]["ana"] >= 0 and a["karar"]["karar"] == "BEKLE"
    cr = _carpici(a)
    secmeli = [("carpici", cr[0] if cr else None)]
    if ck_ok:
        secmeli.insert(0, ("alim", f"Daha rahat alım yeri {f(ck['tetik'])} civarı, stop {f(ck['stop'])}."))
    dr = [b for b in sv["direnc"] if b["sinif"] >= 1]
    if dr and (dr[0]["alt"] - fy) <= .75 * at:
        secmeli.append(("yer", f"Şu an {bolge(dr[0])} direncinin dibinde."))
    elif sv["destek"] and (fy - sv["destek"][0]["ust"]) <= .5 * at and sv["destek"][0]["sinif"] >= 1:
        secmeli.append(("yer", f"Şu an {bolge(sv['destek'][0])} desteğinin hemen üstünde."))
    top = sum(_kelime(m) for m in parca.values() if m)
    for k, m in secmeli:
        if m and top + _kelime(m) <= 55:
            parca[k] = m
            top += _kelime(m)
    for m in cr[1:]:                                                           # kısa kaldıysa sıradaki bulgular
        if top >= 42:
            break
        if top + _kelime(m) <= 55:
            parca["carpici"] = (parca["carpici"] + " " if parca["carpici"] else "") + m
            top += _kelime(m)
    return " ".join(m for m in parca.values() if m)


# ------------------------------------------------------------------ ayrıntı
def _plan_metni(p: dict, a: dict) -> str:
    if p.get("calisti"):
        g = f"Bu alım yeri son kapanışta çalıştı: fiyat {'direnci hacimle aştı' if p['calisti'] == 'yukari' else 'desteğe inip yükselerek kapandı'}. Kurala göre giriş ertesi açılıştır, {f(p['giris_ust'])} üstünde açılırsa kovalanmaz. Kural geçmişte kazandırmadığı için yalnız izlenir."
    elif p["kod"] == "yukari":
        g = (f"{f(p['tetik'])} üstünde günlük kapanış ve ortalamanın en az 1,2 katı hacim gerekir; gün içi aşma yetmez. Giriş ertesi açılıştır, {f(p['giris_ust'])} üstünde açılırsa kovalanmaz. "
             f"Kaçırılırsa fiyatın {f(p['tetik'])} civarına dönüp tutunması ikinci fırsattır.")
    else:
        g = f"Fiyat {f(p['tetik'])} civarına inip o gün yükselerek kapanmalı; yalnız değmesi yetmez. Giriş ertesi açılıştır, {f(p['giris_ust'])} üstünde açılırsa beklenir."
    kr, ro = p["kod"] == "yukari", s(max(p["ro"], 0))
    ek = f" Stop {f(p['stop'])}, hedefler {f(p['h1'])} ve {f(p['h2'])}. " + (f"Masraf dahil 1 lira riske {ro} lira kazanç yeri var." if kr else f"Masraflar düşülünce riske atılan her liraya {ro} lira kazanç yeri kalıyor.")
    if not p["uygun"]:
        ek += (" Bu oran dar, kırılsa bile iyi bir fırsat sayılmaz." if kr else " Oran yetersiz, bu destekten alım cazip değil.") if p["ro"] < 1.5 and "yakın" not in p["neden"] else (" İlk hedef girişe çok yakın, bu kırılım yer bırakmıyor." if kr else " Hemen üstünde direnç var, bu alım yer bırakmıyor.")
    if not p["yakin"]:
        ek += f" Kırılım yeri bugünkü fiyatın {y(abs(p['uzaklik']))} üstünde; yakın bir plan değil." if kr else f" Alım yeri bugünkü fiyatın {y(abs(p['uzaklik']))} altında; şimdilik uzak."
    return g + ek


def _olasilik(b: dict) -> str:
    if not b.get("deginde"):
        return ""
    d = b["deginde"]
    m = f"Benzer güçteki {'dirençlere' if b['yon'] > 0 else 'desteklere'} gelen fiyat geçmişte 100 kerede yaklaşık {100 * d['doner']:.0f} kez döndü, {100 * d['kirar']:.0f} kez kırıp geçti"
    return m + (f"; 20 gün içinde buraya değme ihtimali ise yaklaşık {y(b['degme'])}." if b.get("degme") is not None else ".")


def _seviye_cumlesi(b: dict) -> str:
    ad = "direnç" if b["yon"] > 0 else "destek"
    nd = [n for n in b["neden"] if "dönü" not in n or "haftalık" in n][:3]
    gc = f"son bir yılda {b['gelis']} kez gelindi, " + (f"{b['tepki']} kez belirgin tepki verdi" if b["tepki"] else "belirgin tepki vermedi") if b["gelis"] else "henüz sınanmadı"
    return f"{bolge(b)} ({b['guc']} {ad}, {y(b['uzaklik'], 1, True)}): {gc}" + (f"; dayanağı: {', '.join(nd)}" if nd else "") + ("; hem destek hem direnç olarak çalışmış" if b["rol_degisti"] else "") + "."


def ayrinti(a: dict) -> list[dict]:
    """[{baslik, metin, kanit}] — şartname bölüm 9'daki sıra."""
    if not a["gecerli"]:
        return []
    o, yp, tr, mo, hc, oy, g, z, sv, sn = (a[k] for k in ("okuma", "yapi", "trend", "momentum", "hacim", "oynaklik", "goreli", "zaman", "seviyeler", "senaryo"))
    out: list[dict] = []

    def ekle(b, m, k=""):
        m = " ".join(q for q in m if q) if isinstance(m, list) else m
        if m:
            out.append(dict(baslik=b, metin=m, kanit=k))

    gn, m = a["genislik"], []
    if g["var"]:
        m.append(f"BIST 100 son bir ayda {y(g['endeks'][20], 1, True)}, uzun vadeli yönü {YON[g['endeks_yon']]}.")
        m.append(f"Hisse aynı ayda endeksten {y(abs(g['fark'][20]), 1)} {'daha iyi' if g['fark'][20] >= 0 else 'daha kötü'}, üç ayda {y(abs(g['fark'][60]), 1)} {'daha iyi' if g['fark'][60] >= 0 else 'daha kötü'}.")
        if g["sektor"]:
            m.append(f"Kendi sektöründeki {g['sektor']['n']} hissenin ortancasına göre üç aylık farkı {y(g['sektor']['fark60'], 1, True)}.")
    if gn:
        m.append(f"BIST 50 hisselerinin {y(gn['ust50'])} kadarı 50 günlük ortalamasının üstünde: {gn['durum']}.")
    if a["rotasyon"]:
        m.append(f"Göreli güç haritasında yeri: {a['rotasyon']['ceyrek']}.")
    ekle("Genel piyasa görünümü", m, f"beta {s(a['risk']['beta'])}" if a["risk"] and a["risk"]["beta"] is not None else "")
    s200 = o["ort"]["S200"]
    ekle("Ana trend", [f"Koşul: {a['rejim']['ad']} ({a['rejim']['neden']}).", f"Fiyat 200 günlük ortalamanın ({f(sn_fiyat(s200))}) {y(abs(o['fiyat'] / s200 - 1), 1)} {'üstünde' if o['fiyat'] > s200 else 'altında'}.",
                       f"Trend {tr['guc']}, hareket {tr['hiz']}; fiyat {tr['yas']} gündür 50 günlük ortalamanın {'üstünde' if tr['yas_yon'] > 0 else 'altında'}."],
         f"ADX {s(tr['adx'] or 0)} · 60 günlük eğim {y(tr['egim60'], 0, True)} · uyum R² {s(tr['r2'], 2)}")
    e, dz, m = yp["gunluk"]["son"], yp["gunluk"]["dizi"], []
    m.append({"yukselis": "Günlük tepe ve dipler yükseliyor.", "dusus": "Günlük tepe ve dipler alçalıyor.", "yatay": "Günlük tepe ve dipler aynı yöne gitmiyor."}.get(yp["gunluk"]["yapi"], ""))
    m.append({1: "Haftalık yapı yukarı.", -1: "Haftalık yapı aşağı.", 0: "Haftalık yapı kararsız."}[yp["haftalik"]["yon"]])
    if e:
        m.append(f"Son olay {e['tarih']:%d.%m} tarihinde {f(e['seviye'])} seviyesinde {YON[e['yon']]} yönlü {YAPI_AD[e['tur']]}" + (", ama tutmadı" if e["basarisiz"] else ", hâlâ geçerli" if e["gecerli"] else ", artık geçerli değil")
                 + (f"; {e['geri_test']:%d.%m} günü seviyeye dönüp tutundu" if e["geri_test"] is not None and e["gecerli"] else "") + ".")
    if yp["gunluk"]["olusan"]:
        q = yp["gunluk"]["olusan"]
        m.append(f"{f(q['fiyat'])} yeni bir {'tepe' if q['yon'] > 0 else 'dip'} olabilir ama henüz onaylanmadı.")
    ekle("Piyasa yapısı", m, " → ".join(f"{q['sinif']} {f(q['fiyat'])}" for q in dz[-4:]))
    yk = [b for b in (sv["direnc"][:2][::-1] + sv["destek"][:2])]
    on = next((b for b in sorted(sv["direnc"] + sv["destek"], key=lambda b: b["atr_uzaklik"]) if b["sinif"] >= 1), None)
    ekle("Kritik destek ve dirençler", [_seviye_cumlesi(b) for b in yk] + ([_olasilik(on)] if on else []), "")
    ar, ek = a["kanit"]["arti"], a["kanit"]["eksi"]
    ekle("Alıcı ve satıcı gücü", [f"Alıcılardan yana: {', '.join(AILE[k] for k in ar)}." if ar else "Alıcılardan yana belirgin bir kanıt yok.", f"Satıcılardan yana: {', '.join(AILE[k] for k in ek)}." if ek else "",
                                  a["mum"] and a["mum"]["yon"] * 1 != 0 and f"Son mum {a['mum']['ad']}: {a['mum']['anlam']}." or ""],
         f"teknik uyum {a['kanit']['uyum']:+.0f} (−100 ile +100 arası; başarı ihtimali değildir)".replace("-", "−"))
    if hc["var"]:
        m = [f"Bugünkü hacim 20 günlük ortalamanın {s(hc['bugun'])} katı." if hc["bugun"] else ""]
        if hc["yukselis_dusus"]:
            r = hc["yukselis_dusus"]
            m.append("Yükselen günlerin hacmi düşen günlerden yüksek; yükselişin arkasında alıcı var." if r > 1.15 else "Düşen günlerin hacmi daha yüksek; satış daha istekli." if r < .87 else "Yükselen ve düşen günlerin hacmi birbirine yakın; hacim yön söylemiyor.")
        if hc["sessiz_dusus"]:
            m.append("Son gerileme düşük hacimli; panik satışına benzemiyor.")
        if hc["buyuk"]:
            q = hc["buyuk"][-1]
            m.append(f"{q['tarih']:%d.%m} günü olağan dışı hacim vardı ({s(q['kat'])} kat, {'yükselen' if q['yon'] > 0 else 'düşen'} gün); kimin işlem yaptığını bu veri göstermez.")
        ekle("Hacim değerlendirmesi", m, f"CMF {s(hc['cmf'] or 0, 2)} · MFI {s(hc['mfi'] or 0, 0)}")
    else:
        ekle("Hacim değerlendirmesi", "Hacim verisi yeterli değil; bu yüzden hacimden sonuç çıkarılmadı.")
    m = [f"Hareketin gücü {'alıcılardan yana' if mo['oy'] > .25 else 'satıcılardan yana' if mo['oy'] < -.25 else 'dengede'} ve {mo['degisim']}."]
    if mo["asiri"]:
        m.append(f"RSI {s(mo['rsi'], 0)}: {mo['asiri']}, tek başına alım ya da satım nedeni değil.")
    uy = mo["uyumsuzluk"]
    if uy:
        m.append(f"{uy['tarih']:%d.%m} dönüşünde {uy['tur']} uyumsuzluk var: " + ("hareket sürüyor gibi görünse de gücü azalıyor." if not uy["gizli"] else ("ana yönün sürdüğünü düşündüren bir işaret." if uy["yon"] == o["ana"] else f"ana yöne ters, {'yukarı' if uy['yon'] > 0 else 'aşağı'} yönü düşündüren bir işaret." if o["ana"] else f"{'yukarı' if uy['yon'] > 0 else 'aşağı'} yönü düşündüren bir işaret.")) + " Bu işaret ölçümlerimizde kanıtlanmadı.")
    ekle("Momentum değerlendirmesi", m, f"RSI {s(mo['rsi'])} (ortalaması {s(mo['rsi_ort'])}) · MACD {s(mo['macd'], 2)} / {s(mo['macd_sinyal'], 2)}")
    fr = a["formasyon"][:2]
    ekle("Formasyonlar", [f"{q['ad'].capitalize()} {q['durum']}" + (f"; belirleyici fiyat {f(sn_fiyat(q['boyun']))}" if q["boyun"] else "") + (f", geometrik hedefi {f(sn_fiyat(q['hedef']))}" if q["hedef"] and q["hedef"] > 0 else "") + "." for q in fr]
         + ["Formasyonların tek başına kazandırdığını ölçümlerimizde göremedik."] if fr else "Kurallara tam uyan bir formasyon yok; zorlama etiket koymuyorum.")
    lk, m = a["likidite"], []
    m += [f"{f(q['fiyat'])} civarında {q['adet']} eşit tepe var; üstünde bekleyen emirler olabilir." for q in lk["ust"][:1]] + [f"{f(q['fiyat'])} civarında {q['adet']} eşit dip var; altında zarar kes emirleri birikmiş olabilir." for q in lk["alt"][:1]]
    if lk["supurme"]:
        q = lk["supurme"]
        m.append(f"{q['tarih']:%d.%m} günü {f(q['fiyat'])} {'altına' if q['yon'] > 0 else 'üstüne'} sarkıp geri döndü; olası bir likidite alımı.")
    if a["smc"]:
        m.append(f"Fiyat son 60 günlük aralığın {a['smc']['yer_ad']}.")
    ekle("Likidite bölgeleri", m, "Yalnız fiyat ve hacimden tahmindir; gerçek emirlerin yeri bilinmez.")
    dl = z["dilimler"]
    ekle("Zaman dilimleri arasındaki uyum", [z["cumle"]], " · ".join(f"{DILIM_AD[k]} {YON[v['yon']]}" for k, v in dl.items() if v))
    kr, ck, asg = sn["kirilim"], sn["cekilme"], sn["asagi"]
    ekle("Olumlu senaryo (kırılım)", _plan_metni(kr, a) if kr else "Üstte kayıtlı direnç yok; kırılım planı kurulamaz, geri çekilme beklenir.")
    if asg:
        ekle("Olumsuz senaryo", [f"{f(asg['bolge']['alt'])} altına sarkma ilk uyarıdır; {f(asg['kayip'])} altında günlük kapanış {bolge(asg['bolge'])} desteğinin kaybedildiği anlamına gelir."
                                 if asg["kayip"] < asg["bolge"]["alt"] else f"{f(asg['kayip'])} altında günlük kapanış {bolge(asg['bolge'])} desteğinin kaybedildiği anlamına gelir.",
                                 f"Sonraki destek {bolge(asg['sonraki'])} ({y(asg['sonraki']['uzaklik'], 1, True)})." if asg["sonraki"] else "Altında yakın destek yok.", "Elinde varsa bu kapanış, pozisyonu gözden geçirme yeridir."])
    else:
        ekle("Olumsuz senaryo", "Altta güçlü bir destek görünmüyor; düşüşte tutunacak yer belli değil.")
    ol = sn["once"]
    dr1, ds1 = next((b for b in sv["direnc"] if b["sinif"] >= 1), None), next((b for b in sv["destek"] if b["sinif"] >= 1), None)
    ekle("Yatay senaryo", [f"Fiyat {bolge(ds1)} ile {bolge(dr1)} arasında kaldıkça yön çıkmaz; ortada işlem yapmanın getirisi riskine değmez." if dr1 and ds1 else "Net bir aralık yok.",
                           f"Yalnız uzaklıklara bakan geçmiş tabloya göre 20 gün içinde önce {f(ol['ust_fiyat'])} görülme payı {y(ol['ust'])}, önce {f(ol['alt_fiyat'])} görülme payı {y(ol['alt'])}" + (f", ikisine de değmeme payı {y(ol['hic'])}." if ol["hic"] >= .01 else ".") if ol else "",
                           f"Bu hissenin 20 günlük olağan hareket alanı {f(sn_fiyat(a['bant'][20][0]))}–{f(sn_fiyat(a['bant'][20][1]))}." if 20 in a["bant"] else ""],
         "Bu paylar yön üstünlüğü değildir; yakın olan seviyeye değmek daha kolaydır." if ol else "")
    ekle("İşlem fırsatları (geri çekilme)", _plan_metni(ck, a) if ck else "Altta alım için kullanılabilecek bir destek yok.")
    m = [f"Hissenin günlük olağan oynaması {y(oy['atr_yuzde'], 1)}."]
    if a["risk"]:
        m.append(f"Kötü bir günde (yirmi günde bir) kayıp {y(abs(a['risk']['kotu_gun']), 1)} ya da fazla olmuş; son bir yıldaki en derin geri çekilme {y(abs(a['risk']['dusus']))}.")
    p = next((q for q in (ck, kr) if q and q["uygun"]), None)
    if p and p["lot"]:
        m.append(f"{f(a['sermaye'])} TL sermayede işlem başına %1 risk kuralıyla {p['ad'].lower()} planında en çok {f(p['lot'])} lot; stop çalışırsa kayıp yaklaşık {f(round(p['en_cok_kayip']))} TL.")
    ekle("Risk değerlendirmesi", m + [c for c in a["celiski"] if c != z["cumle"]][:2], "Fiyat stopun altında açılırsa kayıp daha büyük olur.")
    k, ge = a["karar"], a["gecersizlik"]
    son = {"AL": "Alım kuralının şartları tamam." if k["kanitli"] else "Karar gözlem.", "BEKLE": f"Karar bekle: {k['neden']}.", "UZAK DUR": f"Karar uzak dur: {k['neden']}."}[k["karar"]] + (" " + k["not"] if k["not"] else "")
    ekle("Analistin nihai görüşü", [son, f"Yükseliş için eksik olan: {'; '.join(a['eksik'][:3])}." if a["eksik"] and k["karar"] != "AL" else "",
                                    f"Bu görüş {f(ge['fiyat'])} {'altında' if ge['yon'] < 0 else 'üstünde'} günlük kapanışla değişir." if ge else ""], "Yatırım tavsiyesi değildir.")
    return out
