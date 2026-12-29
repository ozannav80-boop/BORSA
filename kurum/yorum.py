"""Analist yorumu: motorun nesnesini konuşma diline çevirir. Hesap yapmaz, nesnede olmayan fiyat ya da yüzde yazamaz.

kisa(a): 40-55 kelime, yaklaşık 20 saniye. ayrinti(a): 16 başlık; her başlığın altında dayandığı ölçüler durur.
Cümleler rejime, en çarpıcı bulguya ve fiyatın yerine göre seçilir. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import zlib

from kurum import cumle, olasilik, pazar
from kurum.olasilik import seviye_rastgeleden_iyi
from kurum.anlam import SOZ, ara_direncler, bant_yeri
from kurum.bicim import adet, bolge, direncler, f, oran, s, y
from kurum.motor import AILE
from kurum.pozisyon import lot_eki
from kurum.yapi import AD as YAPI_AD, cumle as yapi_cumle
from kurum.zaman import AD as DILIM_AD

EGIM = {"hızlanıyor": "dikleşiyor", "yavaşlıyor": "yatıklaşıyor", "yön değiştiriyor": "dönüyor", "sabit": "aynı"}      # trendin hızı ortalamanın eğimidir; günlük alım satım gücü (momentum) ayrı yazılır
YON = {1: "yukarı", 0: "kararsız", -1: "aşağı"}


def _durum(a: dict) -> str:
    """Açılış cümlesi: koşul + o hissede bunu en iyi gösteren ölçü (ortalamaya uzaklık, süre, tepe-dip düzeni)."""
    n, k, o, t, yp, sv = a["ad"], a["rejim"]["kod"], a["okuma"], a["trend"], a["yapi"]["gunluk"]["yapi"], a["seviyeler"]
    u, yas, ust50 = o["fiyat"] / o["ort"]["S200"] - 1, t["yas"], t["yas_yon"] > 0
    e = a["yapi"]["gunluk"]["son"]
    zirve = a["fiyat"] / float(a["x"]["High"].tail(60).max()) - 1
    if k == "guclu_yukselis":
        return f"{n} {yas} gündür 50 günlük ortalamasının üstünde; kontrol alıcılarda." if ust50 and yas >= 20 else f"{n} güçlü bir yükseliş trendinde, dipleri de yükseliyor." if yp == "yukselis" else f"{n} güçlü bir yükselişte, kontrol alıcılarda."
    if k == "zayif_yukselis" and yp != "dusus" and a["fiyat"] >= .99 * float(a["x"]["High"].tail(250).max()):      # son bir yılın zirvesindeki hisseye "güç toplamış değil" denmez
        return f"{n} son bir yılın zirvesinde; yönü yukarı."
    if k == "zayif_yukselis":
        return f"{n} uzun vadede yukarı yönlü ama son tepeleri alçalıyor." if yp == "dusus" else f"{n} yukarı yönlü ama hareket henüz güç toplamış değil."
    if k == "guclu_dusus":
        return (f"{n} sert düşmüş: 200 günlük ortalamasının {y(-u)} altında." if u <= -.2 else f"{n} {yas} gündür 50 günlük ortalamasının altında, satıcılar baskın." if not ust50 and yas >= 25
                else f"{n} düşüşte; her yeni tepe öncekinden alçak kalıyor." if yp == "dusus" else f"{n} düşüşte ve satıcılar hâlâ baskın.")
    if k == "zayif_dusus":
        return f"{n} hâlâ düşüş yönünde ama son dipleri yükseliyor." if yp == "yukselis" and not (e and e["yon"] < 0 and e["gecerli"]) else f"{n} düşüş eğiliminde, " + {"yavas": "yalnız satışın hızı kesilmiş.", "suruyor": "satış baskısı sürüyor.", "sertlesti": "satış yeniden sertleşti."}[a["anlam"]["satis"]]
    if k == "yukari_aday":
        return f"{n} toparlanıyor, dipleri yükseliyor; uzun vadeli yönü ise henüz yukarı dönmedi."
    if k == "asagi_aday":
        return f"{n} zayıflıyor, tepeleri alçalıyor; uzun vadeli yönü henüz tam bozulmadı."
    if k == "yatay":
        ds, dr = (next((b for b in sv[q] if b["sinif"] >= 1), None) for q in ("destek", "direnc"))
        return f"{n} {f(ds['alt'])} ile {f(dr['ust'])} arasında gidip geliyor, yön seçmiş değil." if ds and dr and dr["ust"] / ds["alt"] < 1.3 else f"{n} net bir yön seçmiş değil."
    if k == "sikisma" and a["anlam"]["gun"]:                                          # ASTOR 21.12.2026: %10 düştüğü gün "sıkışıyor" denmez
        return f"{n} {a['oynaklik']['sikisma_gun']} günlük dar alanın ardından sert {'yükseldi' if a["anlam"]["gun"] > 0 else 'düştü'}; tek gün yönü kesinleştirmez."
    if k == "sikisma":
        return (f"{n} {a['oynaklik']['sikisma_gun']} günlük dar alanının {'üstünde' if a['anlam']['dar_cikis'] > 0 else 'altında'} kapattı; çıkışın kalıcı olup olmadığını sonraki günler gösterir." if a["anlam"]["dar_cikis"]
                else f"{n} {a['oynaklik']['sikisma_gun']} gündür dar bir alanda sıkışıyor; sert hareket gelebilir ama yönü belli değil.")
    return {"genisleme": f"{n} olağanın çok üstünde sert hareket ediyor; böyle günlerde acele pahalıya gelir.", "donus": f"{n} yön değiştirmeye çalışıyor; ana yöne ters ilk kırılım geldi.",
            "duzeltme": f"{n} uzun vadeli yükselişini koruyor ama son günlerde sert geri çekildi; zirvesinden {y(-zirve)} geride." if a["anlam"]["sert_5"] else f"{n} uzun vadede hâlâ yukarı yönlü ama kısa ortalamalarının altında; son 60 günün zirvesinden {y(-zirve)} aşağıda." if zirve <= -.03 else f"{n} uzun vadede hâlâ yukarı yönlü ama şu an kısa ortalamalarının altında.",
            "tepki": f"{n} toparlanıyor ama hâlâ 200 günlük ortalamasının {y(-u)} altında." if u <= -.02 else f"{n} toparlanıyor ama uzun vadeli düşüş henüz bitmiş değil."}[k]


def hacim_soz(h: dict) -> str:
    """Hacmin yönü tek yerden: 'alış günlerinde daha yüksek' yalnız gerçekten öyleyse yazılır; değilse yönün nedeni söylenir."""
    r, oy = h["yukselis_dusus"] or 1.0, h["oy"]
    if oy > 0:
        return "hacim alış günlerinde daha yüksek" if r > 1.15 else "hacim alıcıdan yana"
    return "hacim satış günlerinde daha yüksek" if r < .87 else "hacim satıcıdan yana"


def _hacim_ayrinti(h: dict) -> str:
    r, oy = h["yukselis_dusus"], h["oy"]
    neden = lambda y_: ("fiyat gün içinde çoğu kez " + ("tepeye" if y_ > 0 else "dibe") + " yakın kapanmış") if (h["cmf"] or 0) * y_ > .02 else ("hacmin birikimi " + ("yukarı" if y_ > 0 else "aşağı") + " dönmüş")
    if oy >= .25:
        return "Yükselen günlerin hacmi düşen günlerden yüksek; yükselişin arkasında alıcı var." if r > 1.15 else f"Yükselen ve düşen günlerin hacmi yakın ama {neden(1)}; hacim alıcıdan yana."
    if oy <= -.25:
        return "Düşen günlerin hacmi daha yüksek; satış daha istekli." if r < .87 else f"Yükselen ve düşen günlerin hacmi yakın ama {neden(-1)}; hacim satıcıdan yana."
    return "Yükselen günlerin hacmi daha yüksek ama öbür hacim ölçüleri bunu doğrulamıyor; hacim net yön söylemiyor." if r > 1.15 else "Düşen günlerin hacmi daha yüksek ama öbür hacim ölçüleri bunu doğrulamıyor; hacim net yön söylemiyor." if r < .87 \
        else "Yükselen ve düşen günlerin hacmi birbirine yakın; hacim yön söylemiyor."


def bollinger_soz(a: dict) -> str:
    """Son kapanış Bollinger bandının dışındaysa ne demek olduğu; içindeyse boş. Yalnız açıklar: bant bu projede tek başına sinyal olarak geçmedi (RAPOR_41), karara girmez."""
    o, yer = a["okuma"]["ort"], bant_yeri(a)
    if yer in ("ust_ucu", "alt_ucu"):
        u = yer == "ust_ucu"
        return f"Fiyat Bollinger {'üst' if u else 'alt'} bandına ({f(sn_fiyat(o['BBU' if u else 'BBL']))}) dayandı: son 20 günün olağan aralığının {'üst' if u else 'alt'} ucunda."
    if yer == "ust":
        return f"Fiyat Bollinger üst bandının ({f(sn_fiyat(o['BBU']))}) dışında kapandı: son 20 günün olağan aralığını yukarı aştı, hareket güçlü ama gergin; dinlenme gelirse şaşırtmaz."
    if yer == "alt":
        return f"Fiyat Bollinger alt bandının ({f(sn_fiyat(o['BBL']))}) dışında kapandı: son 20 günün olağan aralığını aşağı aştı, satış sert; tepki gelebilir ama dip oldu demek değildir."
    return ""


def temettu_payi(a: dict) -> float:
    """Son gün temettü günüyse düşüşün temettüden gelen payı (oran), değilse 0."""
    return sum(q["oran"] for q in a.get("temettu") or [] if q["tarih"] == a["tarih"])


def temettu_notu(a: dict, gun: int = 60) -> str:
    """Yakın zamanda %1 ve üstü temettü ödendiyse açıklama; yoksa boş."""
    son = a["x"].index[-gun:][0]
    l = [q for q in a.get("temettu") or [] if q["tarih"] >= son and q["oran"] >= .01]
    return " ".join(f"{q['tarih']:%d.%m.%Y} günü hisse başına {f(round(q['tutar'], 2))} lira temettü ödendi ({y(q['oran'], 1)}); o günkü düşüşün bu kadarı satış değildir." for q in l) + (" Endeksle kıyas temettü eklenerek yapıldı." if l else "")


def _carpici(a: dict) -> list[str]:
    """O gün söylenmeye değer bulgular, en önemlisi başta. İlki yazılır; yorum kısa kaldıysa sıradakiler eklenir."""
    out: list[str] = []
    n = a["anlam"]
    o, g, h, e = a["okuma"], a["goreli"], a["hacim"], n["olay"]
    uy, c = a["momentum"]["uyumsuzluk"], a["x"]["Close"]
    son, once50, ort50 = float(c.iloc[-1] / c.iloc[-2] - 1), c.iloc[-2] - a["x"]["S50"].iloc[-2], o["ort"]["S50"]
    if a["anlam"]["gun"]:                                  # günün kendisi haberse önce o söylenir
        gecis = " 50 günlük ortalamasının " + ("üstüne çıktı" if son > 0 else "altına indi") if (once50 < 0 < o["fiyat"] - ort50 or once50 > 0 > o["fiyat"] - ort50) else ""
        tp = temettu_payi(a)
        ek = f"; {y(tp, 1)} kadarı temettü" if tp >= .01 and son < 0 else ""
        out.append(f"Son gün {y(abs(son), 1)} {'yükselip' if son > 0 else 'düşüp'}{gecis}{ek}." if gecis else f"Son gün {y(abs(son), 1)} {'yükseldi' if son > 0 else 'düştü'}{ek}.")
        if n["hacim_kat"]:                                 # sert gün büyük hacimle geldiyse ikisi tek cümledir
            out[0] = f"{out[0][:-1]}, hacim olağanın {s(n['hacim_kat'])} katıydı."
    elif n["hacim_kat"]:
        out.append(f"Son gün hacim olağanın {s(n['hacim_kat'])} katıydı.")
    if e and e["taze"]:
        hc = " Hacim de destekliyor." if (e["hacim"] or 0) >= 1.2 else " Ama hacim zayıf kaldı." if e["hacim"] and e["hacim"] < .9 else ""
        out.append(f"{f(e['seviye'])} seviyesini {'yukarı' if e['yon'] > 0 else 'aşağı'} kırdı.{hc}")
    if e and e["anilir"]:
        out.append(f"{f(e['seviye'])} {'üstüne ilk çıkış' if e['yon'] > 0 else 'altına ilk sarkma'} tutmamıştı, fiyat yeniden {'üstünde' if e['yon'] > 0 else 'altında'}." if e["hal"] == "yeniden"
                   else f"{f(e['seviye'])} {'üstüne çıkış' if e['yon'] > 0 else 'altına sarkma'} tutmadı, fiyat geri döndü.")
    if n["uzama"] == "cok":
        out.append("Fiyat kısa sürede çok uzaklaştı; buradan kovalamak riskli.")
    if uy and not uy["gizli"] and uy["yon"] * (o["ana"] or o["kisa"]) < 0:
        out.append("Son hareket öncekinden daha güçsüz, yorulma var." if uy["yon"] < 0 else "Satış öncekinden daha güçsüz, baskı azalıyor.")
    if g["var"] and g["fark"][60] >= .08:
        out.append("Buna karşın son üç ayda endeksten güçlü kaldı." if o["ana"] < 0 else "Son üç ayda endeksten belirgin güçlü.")
    if g["var"] and g["fark"][60] <= -.08:
        out.append("Ama son üç ayda endeksin gerisinde kaldı." if o["ana"] > 0 else "Son üç ayda endeksin de gerisinde.")
    if h["var"] and h["oy"] <= -.35:
        out.append(f"H{hacim_soz(h)[1:]}.")
    if h["var"] and h["oy"] >= .35:
        out.append(("Tek olumlu işaret, " + ("alış günlerinde hacmin daha yüksek olması." if (h["yukselis_dusus"] or 1) > 1.15 else "hacmin alıcıdan yana olması.")) if o["ana"] < 0 else f"H{hacim_soz(h)[1:]}.")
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


DURUS = {"uzak_zayif": "Yeni alım için uygun değil; geçen ay sonunda BIST 50'nin en zayıf üçte birindeydi.", "kovalama": "Kovalamadan geri çekilmeyi beklemek daha sağlıklı.",
         "alim_bekle": "Şimdilik acele etmeden alım yerini beklemek daha mantıklı.", "guclu_degil": "Yönü iyi ama BIST 50'nin en güçlüleri arasında değil; beklemek daha mantıklı.",
         "kirilim_bekle": "Şimdilik kırılım onayını beklemek daha mantıklı.", "bekle": "Şimdilik beklemek daha mantıklı.", "plan_yok": "Şimdilik beklemek daha mantıklı; kazancı riskine değen bir yer yok."}


def kalkar_soz(ge: dict | None, gun: str = "günlük ", bas: bool = False) -> str:
    """İki basamağın öteki yarısı: uyarının kalktığı fiyat. Ayrı bir basamak yoksa boş. Uyarının adı ekrandaki karar etiketiyle aynıdır (altın, kripto ve ABD'de etiket GÖZLEM'dir)."""
    return f"{ge['uyari'].capitalize() if bas else ge['uyari']} {f(ge['kalkar'])} üstünde {gun}kapanışla kalkar" if ge and ge["kalkar"] is not None else ""


def _durus(a: dict, basamak: bool = True) -> str:
    n, k = a["anlam"], a["karar"]
    if n["durus"] == "al":
        p = a["senaryo"]["cekilme"]
        ks = f"stop {f(p['stop'])}, ilk hedef {f(p['h1'])}"
        return f"Alım kuralının şartları bugün tamam: {ks}." if k["kanitli"] else f"Alım yeri çalıştı ({ks}) ama bu kural geçmişte kazandırmadı; yalnız gözlem."
    if n["durus"] == "uzak_yon":
        ge = n["gorus"]
        ks = kalkar_soz(ge, "") if basamak and ge and ge["doner"] else ""
        return "Yeni alım için erken" + (f"; {ks + ', ' if ks else ''}görüşüm {f(ge['fiyat'])} üstünde kapanışla {ge['fiil']}." if ge and ge["yon"] > 0 else "; önce hissenin güçlenmesi gerekir.")
    return DURUS[n["durus"]]


def yer_soz(a: dict) -> str:
    """'Kazanç yeri' hangi dirence kadar: arada zayıf direnç varsa hesap ilk belirgin dirence göredir ve öyle söylenir."""
    an = a["anlik"]
    return f"asıl dirence ({f(an['hedef'])}) {y(an['kazanc'], 1)} yer" if an["ara"] else f"ilk dirence {y(an['kazanc'], 1)} yer"


def ara_soz(a: dict) -> str:
    ar = a["anlik"]["ara"]
    return f" Ondan önce {bolge(ar)} ara direnci var." if ar else ""


def risk_soz(ag: dict) -> str:
    """Aşağıdaki ilk fiyatın ne olduğu; rol anlam listesinden gelir."""
    return {"ilk_uyari": "ilk uyarıdır", "destek_kaybi": "risk artışıdır", "bozulma": "tabloyu bozar"}[ag["rol"]]


def sn_fiyat(v: float) -> float:
    from kurum.veri_motoru import adima_yuvarla
    return adima_yuvarla(v)


def _kelime(m: str) -> int:
    return len([w for w in m.split() if any(c.isalnum() for c in w)])


@pazar.metin
@cumle.dogrula
def kisa(a: dict) -> str:
    """Zorunlu: durum, yukarı, aşağı, duruş. Yer kaldıkça: çarpıcı bulgu, geri çekilme yeri, engelin yakınlığı."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return f"{a['ad']} için güvenilir yorum yapamıyorum: {a['karar']['neden']}"
    sn = a["senaryo"]
    kr, n = sn["kirilim"], a["anlam"]
    uzak = kr and kr["uzaklik"] > .12
    b1, b2 = a["birincil"], a["ikincil"]
    kp = next((q for q in (b1, b2, a["yollar"].get("kirilim")) if q and q["tur"] == "kirilim"), None)
    if kr and kp and kp["ara"]:
        yuk = f"İlk engel {f(kp['tetik'])}" + (f"; üstünde kapanış gelirse bakılacak yer {f(kp['hedef'][0])}" if kp["hedef"] else "") + f". Asıl direnç {f(kr['tetik'])}, uzakta ({y(kr['uzaklik'], 0, True)})."
    elif uzak:
        yuk = f"Yukarıdaki ilk ciddi direnç {f(kr['tetik'])}, bugünkü fiyata uzak ({y(kr['uzaklik'], 0, True)})."
    elif kr and kp and kp["dar"]:
        yuk = f"{f(kr['tetik'])} aşılsa bile hemen üstünde {f(kr['h1'])} var; yeri dar."
    else:
        hd = kp["hedef"][0] if kp and kr and not kp["ara"] and kp["hedef"] else kr["h1"] if kr else None      # kuruşluk hissede ilk hedef eşikle aynı kademeye düşebilir
        arada = ara_direncler(a, kr["tetik"], hd) if kr else []      # eşik ile hedef arasındaki dirençler gizlenmez
        yuk = f"{f(kr['tetik'])} üstünde hacimli kapanış gelirse bakılacak yer {f(hd)}" + (f", arada {direncler(arada)} var." if arada else ".") if kr else f"İlk engel {f(n['ilk_direnc']['ust'])}; üstünde kapanış gelirse sıradaki ara direnç {f(n['ikinci_direnc']['alt'])}." if n["ikinci_direnc"] else f"{f(n['ilk_direnc']['ust'])} üstünde kayıtlı bir direnç yok; orası geçilirse önü açık." if n["ilk_direnc"] else "Üstte kayıtlı bir direnç yok; yükseliş sürerse önü açık."
    ag, asa = n["asagi"], None
    if ag:
        uy_, d1 = SOZ[ag["rol"]], n["ilk_destek"]
        if ag["uzak"]:
            ilk_ = bolge(d1) if d1 else f(ag["fiyat"])
            asa = (f"En yakın destek {ilk_}; {f(ag['fiyat'])} altında {uy_}." if n["yakin_destek"] else f"{bolge(a['yeni_taban'])} yeni taban, henüz onaylanmadı; ilk belirgin destek {ilk_}." if a.get("yeni_taban")
                   else f"Altta yakın destek yok; ilk belirgin yer {ilk_}.")
        else:
            asa = f"{f(ag['fiyat'])} altında {uy_}" + ("; altında yakın destek yok." if ag["bosluk"] else f", sonraki destek {f(ag['hedef'])}." if ag["hedef"] is not None else "; altta yakın destek yok.")
    parca = {"durum": _durum(a), "carpici": None, "yer": None, "yukari": yuk, "alim": None, "asagi": asa, "durus": _durus(a)}
    cr, ck, yk = _carpici(a), n["alim"], n["izle"]
    secmeli = [("carpici", cr[0] if cr else None)]
    if ck:
        secmeli.insert(0, ("alim", f"Geri çekilirse alıcı aranacak yer {f(ck['tetik'])}, stop {f(ck['stop'])}; ama kazanç yeri dar." if ck["ilk_dar"] else f"Daha rahat alım yeri {f(ck['tetik'])} civarı, stop {f(ck['stop'])}."))
    elif yk:
        secmeli.insert(0, ("alim", f"{'Yakın destek çalıştı, yalnız gözlem:' if yk['son_calisti'] else 'Fiyat izlenecek yakın yerde:' if yk['orada'] else 'Geri çekilirse izlenecek yakın yer'} {f(yk['tetik'])}, stop {f(yk['stop'])}."))
    r1, d1 = n["ilk_direnc"], n["ilk_destek"]
    if n["yer"] == "arada":
        secmeli.insert(0, ("yer", [f"Şu an {bolge(d1)} desteği ile {bolge(r1)} direnci arasında sıkışık.", f"Hemen altında {bolge(d1)} desteği, hemen üstünde {bolge(r1)} direnci var.",
                                    f"{bolge(d1)} desteği ile {bolge(r1)} direnci arasında, iki yana da yeri az."][zlib.crc32(f"yer{a['sembol']}{a['tarih']:%Y%m%d}".encode()) % 3]))
    elif n["yer"] == "direnc":
        secmeli.insert(0, ("yer", f"Şu an {bolge(r1)} {'ara direncinin' if r1['sinif'] == 0 else 'direncinin'} dibinde."))
    elif n["yer"] == "destek":
        secmeli.append(("yer", f"Şu an {bolge(d1)} {'ara desteğinin' if d1['sinif'] == 0 else 'desteğinin'} hemen üstünde."))
    elif r1 and r1["sinif"] == 0 and kp and r1["ust"] < kp["tetik"] - 1e-9:           # söylenen eşikten önceki ara direnç gizlenmez (ons altın 21.12.2026)
        secmeli.append(("yer", f"Önünde önce {bolge(r1)} ara direnci var."))
    if n["gun"]:                                                                # günün kendisi haberse önce o yazılır, yer kalmadı diye düşmez
        secmeli.sort(key=lambda q: q[0] != "carpici")
    top = sum(_kelime(m) for m in parca.values() if m)
    if n["gun"] and top + _kelime(cr[0]) > 55:                                  # günün haberi düşmesin: uyarının kalktığı ara basamak kutuda zaten yazıyor
        parca["durus"] = _durus(a, False)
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


@pazar.metin
@cumle.dogrula
def oz(a: dict) -> str:
    """Karar kartındaki tek iki cümle: hissenin hali ve varsa günün haberi. Kilit fiyatlar kartın maddelerinde, alım ve stop Kısa plan'da yazdığı için burada yinelenmez (25.12.2026, kullanıcı isteği)."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return f"{a['ad']} için güvenilir yorum yapamıyorum: {a['karar']['neden']}"
    n = a["anlam"]
    e = n["olay"]
    haber = n["gun"] or n["hacim_kat"] or (e and (e["taze"] or e["anilir"])) or n["uzama"] == "cok"      # _carpici'nin ilk dört bulgusu; gerisi analist anlatımında
    return _durum(a) + (f" {_carpici(a)[0]}" if haber else "")


# ------------------------------------------------------------------ ayrıntı
def _uzak_notu(a: dict, soz: str) -> str:
    """UZAK DUR'da ayrıntıdaki plan hesabı alım önerisi gibi okunmasın: Kısa plan "alım yok" derken burada giriş ve stop yazıyordu (25.12.2026)."""
    return f"{soz}: {a['karar']['neden']}. " if a["anlam"]["durus"].startswith("uzak") else ""


def _plan_metni(p: dict, a: dict) -> str:
    if p.get("calisti"):
        g = f"Bu alım yeri son kapanışta çalıştı: fiyat {'direnci hacimle aştı' if p['calisti'] == 'yukari' else 'desteğe inip yükselerek kapandı'}. Kurala göre giriş ertesi açılıştır, {f(p['giris_ust'])} üstünde açılırsa kovalanmaz. Kural geçmişte kazandırmadığı için yalnız izlenir."
    elif p["kod"] == "yukari":
        g = (f"{f(p['tetik'])} üstünde günlük kapanış ve ortalamanın en az 1,2 katı hacim gerekir; gün içi aşma yetmez. Giriş ertesi açılıştır, {f(p['giris_ust'])} üstünde açılırsa kovalanmaz. "
             f"Kaçırılırsa fiyatın {f(p['tetik'])} civarına dönüp tutunması ikinci fırsattır.")
    else:
        g = (f"Fiyat {f(p['tetik'])} civarına yeniden inip o gün yükselerek kapanmalı; bu yer son gün oluştu, o günkü yükseliş şart sayılmaz." if p.get("yer_hali") == "yeni" else f"Fiyat zaten {f(p['tetik'])} civarında; gün içinde buraya değip yükselerek üstünde kapanmalı, yalnız değmesi yetmez." if p["orada"] else f"Fiyat {f(p['tetik'])} civarına inip o gün yükselerek kapanmalı; yalnız değmesi yetmez.") + f" Giriş ertesi açılıştır, {f(p['giris_ust'])} üstünde açılırsa beklenir."
    kr, ro = p["kod"] == "yukari", oran(p["ro"])
    ek = f" Stop {f(p['stop'])} (fiyat değerse çıkılır), hedefler {f(p['h1'])} ve {f(p['h2'])}" + (f"; güçlü sürerse üçüncü yer {f(p['h3'])}. " if p.get("h3") else ". ") + (f"Masraf dahil 1 lira riske {ro} lira kazanç yeri var." if kr else f"Masraflar düşülünce riske atılan her liraya {ro} lira kazanç yeri kalıyor.")
    # hedeften önceki zayıf dirençler gizlenmez; kırılım planı da varsa geri çekilmede yalnız ilk hedefe kadar olanlar yazılır (gerisi orada yazıyor)
    son_ = p["h2"] if kr or not a["senaryo"]["kirilim"] else p["h1"]
    yol = [bolge(b) for b in a["seviyeler"]["direnc"] if b["sinif"] == 0 and p["giris"] < b["alt"] < son_ and abs(b["alt"] - p["h1"]) > 1e-6]      # hedefin kendisi "yolda" sayılmaz
    if yol:
        ek += f" Yolda zayıf dirençler de var: {', '.join(yol)}."
    ic = next((b for b in a["seviyeler"]["destek"] + a["seviyeler"]["direnc"] if b["alt"] < p["stop"] <= b["ust"] < p["giris"]), None)
    if ic:                                                                      # stopun yeri ölçülmüş kuraldır, değiştirilmez; ama okuyan bilsin
        ek += f" Stop {bolge(ic)} bölgesinin içinde kalıyor: fiyat stopa değip oradan dönebilir." if kr else f" Bu stop {bolge(ic)} bölgesinin içinde; çalıştıktan sonra fiyatın toparlanması şaşırtıcı olmaz."
    if not p["uygun"]:
        ek += (" Bu oran dar, kırılsa bile iyi bir fırsat sayılmaz." if kr else " Oran yetersiz, bu destekten alım cazip değil.") if p["ro"] < 1.5 and "yakın" not in p["neden"] else (" İlk hedef girişe çok yakın, bu kırılım yer bırakmıyor." if kr else " Hemen üstünde direnç var, bu alım yer bırakmıyor.")
    if not p["yakin"]:
        ek += f" Kırılım yeri bugünkü fiyatın {y(abs(p['uzaklik']))} üstünde; yakın bir plan değil." if kr else f" Alım yeri bugünkü fiyatın {y(abs(p['uzaklik']))} altında; şimdilik uzak."
    return g + ek


def taban_soz(a: dict) -> str:
    tb = a["yeni_taban"]
    return f"Son {tb['gun']} işlem gününün {tb['adet']} gününde dip {bolge(tb)} arasında kaldı: yeni bir taban oluşuyor olabilir, henüz onaylanmadı. Geçmişte böyle tabanlar rastgele çizilen banttan iyi tutmadı."


def _yakin_metni(p: dict, a: dict) -> str:
    """Yakın geri çekilme planının kartı: nerede, ne olunca, stop, satış, ne zaman biter, geçmişte ne yaptı."""
    g = f"Bu alım yeri son kapanışta çalıştı: fiyat {f(p['tetik'])} desteğine inip yükselerek kapandı; giriş ertesi açılıştır" if p["son_calisti"] else f"Fiyat {bolge(p['bolge'])} desteğine inip aynı gün yükselerek {f(p['tetik'])} üstünde kapanırsa alım yeri sayılır; giriş ertesi açılıştır"
    m = f"{g}, {f(p['giris_ust'])} üstünde açılırsa beklenir. Stop {f(p['stop'])}: fiyat değerse çıkılır. Satışın yarısı {f(p['h1'])}, kalanı {f(p['h2'])}; masraf dahil 1 lira riske {s(p['ro'])} lira kazanç yeri var."
    yol = [bolge(b) for b in a["seviyeler"]["direnc"] if p["giris"] < b["alt"] < p["h1"] - 1e-6]      # plan 10 güne kadar eski hedefini korur; sonradan oluşan güçlü direnç de söylenir (BRSAN: hedef 816, arada 788,50)
    if yol:
        m += f" Önce şu ara yerlerde satış gelebilir: {', '.join(yol)}."
    return m + ("" if p["son_calisti"] else f" Fiyat buraya gelmeden {f(p['h1'])} görülürse ya da {p['kalan']} işlem günü geçerse plan biter.")


def _olasilik(b: dict) -> str:
    if not b.get("deginde"):
        return ""
    d = b["deginde"]
    m = f"Benzer güçteki {'dirençlere' if b['yon'] > 0 else 'desteklere'} gelen fiyat geçmişte 100 kerede yaklaşık {100 * d['doner']:.0f} kez döndü, {100 * d['kirar']:.0f} kez kırıp geçti" + ("" if seviye_rastgeleden_iyi() else "; aynı uzaklıktaki rastgele bir fiyatta da oran aynıydı")
    return m + (f"; 20 gün içinde buraya değme ihtimali ise yaklaşık {y(b['degme'])}." if b.get("degme") is not None else ".")


def gecmis(b: dict) -> str:
    """Bölgenin kendi yönünden geçmişi: direnç alttan, destek üstten kaç kez denendi. Ters yönden gelişler karıştırılmaz."""
    if b["eski"]:
        return "bir yıldan eski bir yer, yakın zamanda sınanmadı"
    if b["yeni"]:
        return f"son günlerin yeni {'zirvesi' if b['uc'] == 'zirve' else 'dibi'}, henüz sınanmadı"
    ust = b["yon"] > 0
    if not b["gelis"]:
        m = f"son bir yılda {'alttan' if ust else 'üstten'} sınanmadı"
    else:
        kim, yok = ("satış", "satış yemedi") if ust else ("alıcı", "alıcı bulmadı")
        if b["gelis"] == 1:
            son = f" ve {kim} bulup döndü" if b["tepki"] else f", belirgin {yok}"
        else:
            son = f", {b['tepki']} kez {kim} bulup döndü" if b["tepki"] else f", hiçbirinde belirgin {yok}"
        m = f"son bir yılda {'alttan' if ust else 'üstten'} {b['gelis']} kez denendi{son}"
        m += "; sonuncusu henüz belli değil" if b["bekleyen"] else ""
    return m + (f"; fiyat buradan {b['delik']} kez geçti, keskin çizgi değil" if b["delik"] >= 8 else "")


def _seviye_cumlesi(b: dict) -> str:
    ad = "direnç" if b["yon"] > 0 else "destek"
    nd = [n for n in b["neden"] if "tepe/dip" not in n][:3]
    gc = gecmis(b)
    if b["guc"] == "güçlü" and b["gelis"] >= 3 and not b["tepki"]:
        gc += "; işaret sayısı yüksek ama son bir yılda tepki vermemiş, tek başına güvenme"
    return f"{bolge(b)} ({b['guc']} {ad}, {y(b['uzaklik'], 1, True)}): {gc}" + (f"; dayanağı: {', '.join(nd)}" if nd else "") + ("; hem destek hem direnç olarak çalışmış" if b["rol_degisti"] else "") + (f"; {b['igne']} kez iğneyle aşılıp geri dönülmüş" if b["igne"] else "") + "."


@pazar.metin
@cumle.dogrula
def ayrinti(a: dict) -> list[dict]:
    """[{baslik, metin, kanit}] — şartname bölüm 9'daki sıra."""
    pazar.ayarla(a)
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
    if g["var"] and g["sektor_endeks"]:
        q = g["sektor_endeks"]
        m.append(f"{q['ad']} endeksine göre üç aylık farkı {y(q['fark'][60], 1, True)}.")
    if gn:
        m.append(f"BIST 50 hisselerinin {y(gn['ust50'])} kadarı 50 günlük ortalamasının üstünde: {gn['durum']}.")
    if a["rotasyon"]:
        m.append(f"Göreli güç haritasında yeri: {a['rotasyon']['ceyrek']}.")
    ekle("Genel piyasa görünümü", m, f"beta {s(a['risk']['beta'])}" if a["risk"] and a["risk"]["beta"] is not None else "")
    s200 = o["ort"]["S200"]
    from kurum.plan_denetim import ortalama_notu
    ekle("Ana trend", [ortalama_notu(a), f"Koşul: {a['rejim']['ad']} ({a['rejim']['neden']}).", f"Fiyat 200 günlük ortalamanın ({f(sn_fiyat(s200))}) {y(abs(o['fiyat'] / s200 - 1), 1)} {'üstünde' if o['fiyat'] > s200 else 'altında'}.",
                       f"Trend {tr['guc']}, 20 günlük ortalamanın eğimi {EGIM[tr['hiz']]}; fiyat {tr['yas']} gündür 50 günlük ortalamanın {'üstünde' if tr['yas_yon'] > 0 else 'altında'}.",
                       f"Son {tr['kanal']['gun']} günün {'yükselen' if tr['egim60'] > .02 else 'alçalan' if tr['egim60'] < -.02 else 'yatay'} kanalında fiyat {'üst kenarın üstüne taşmış' if tr['kanal']['yer'] > 1 else 'alt kenarın altına sarkmış' if tr['kanal']['yer'] < 0 else 'üst kenara yakın' if tr['kanal']['yer'] > .75 else 'alt kenara yakın' if tr['kanal']['yer'] < .25 else 'orta bölgede'} (kanal {f(sn_fiyat(tr['kanal']['alt']))}–{f(sn_fiyat(tr['kanal']['ust']))})." if tr["r2"] >= .4 else ""],
         f"ADX {s(tr['adx'] or 0)} · 60 günlük eğim {y(tr['egim60'], 0, True)} · uyum R² {s(tr['r2'], 2)}")
    if temettu_notu(a):
        ekle("Temettü", temettu_notu(a))
    e, dz, m = yp["gunluk"]["son"], yp["gunluk"]["dizi"], []
    m.append(yapi_cumle(dz))
    m.append({1: "Haftalık yapı yukarı.", -1: "Haftalık yapı aşağı.", 0: "Haftalık yapı kararsız."}[yp["haftalik"]["yon"]])
    if e:
        m.append(f"Son olay {e['tarih']:%d.%m} tarihinde {f(e['seviye'])} seviyesinde {YON[e['yon']]} yönlü {YAPI_AD[e['tur']]}" + {"yeniden": f", ilk denemede tutmadı ama fiyat şimdi yeniden {'üstünde' if e['yon'] > 0 else 'altında'}", "tutmadi": ", ama tutmadı", "gecerli": ", hâlâ geçerli", "bitti": ", artık geçerli değil"}[a["anlam"]["olay"]["hal"]]
                 + (f"; {e['geri_test']:%d.%m} günü seviyeye {'dönüp üstünde tutundu' if e['yon'] > 0 else 'kadar çıkıp geçemedi'}" if e["geri_test"] is not None and e["gecerli"] else "") + ".")
    if yp["gunluk"]["olusan"]:
        q = yp["gunluk"]["olusan"]
        m.append(f"{f(q['fiyat'])} yeni bir {'tepe' if q['yon'] > 0 else 'dip'} olabilir ama henüz onaylanmadı.")
    ekle("Piyasa yapısı", m, " → ".join(f"{q['sinif']} {f(q['fiyat'])}" for q in dz[-4:]))
    yk = [b for b in (sv["direnc"][:2][::-1] + sv["destek"][:2])]
    on = next((b for b in sorted(sv["direnc"] + sv["destek"], key=lambda b: b["atr_uzaklik"]) if b["sinif"] >= 1), None)
    ekle("Kritik destek ve dirençler", [_seviye_cumlesi(b) for b in yk] + ([_olasilik(on)] if on else []) + ([taban_soz(a)] if a.get("yeni_taban") else []), "")
    ar, ek = a["kanit"]["arti"], a["kanit"]["eksi"]
    ekle("Alıcı ve satıcı gücü", [f"Alıcılardan yana: {', '.join(AILE[k] for k in ar)}." if ar else "Alıcılardan yana belirgin bir kanıt yok.", f"Satıcılardan yana: {', '.join(AILE[k] for k in ek)}." if ek else "",
                                  a["mum"] and a["mum"]["yon"] * 1 != 0 and f"Son mum {a['mum']['ad']}: {a['mum']['anlam']}." or ""],
         f"teknik uyum {a['kanit']['uyum']:+.0f} (−100 ile +100 arası; başarı ihtimali değildir)".replace("-", "−"))
    if hc["var"]:
        m = [f"Bugünkü hacim 20 günlük ortalamanın {s(hc['bugun'])} katı." if hc["bugun"] else ""]
        if hc["yukselis_dusus"]:
            m.append(_hacim_ayrinti(hc))
        if hc["sessiz_dusus"]:
            m.append("Son gerileme düşük hacimli; panik satışına benzemiyor.")
        if hc["buyuk"]:
            q = hc["buyuk"][-1]
            m.append(f"{q['tarih']:%d.%m} günü olağan dışı hacim vardı ({s(q['kat'])} kat, {'yükselen' if q['yon'] > 0 else 'düşen'} gün); kimin işlem yaptığını bu veri göstermez.")
        if yp["gunluk"]["son"] and yp["gunluk"]["son"]["hacim"]:
            hk = yp["gunluk"]["son"]["hacim"]
            m.append(f"Son yapı kırılımı {s(hk)} kat hacimle geldi: {'hacim destekli' if hk >= 1.2 else 'hacmi zayıf' if hk < .9 else 'hacmi olağan'}.")
        if a["profil"]:
            pr = a["profil"]
            m.append(f"Son {pr['gun']} günde en çok işlem {f(sn_fiyat(pr['poc']))} civarında, işlemlerin çoğu {f(sn_fiyat(pr['val']))}–{f(sn_fiyat(pr['vah']))} arasında yapılmış ({pr['yontem']}).")
        if a["vwap"]:
            vw = a["vwap"]
            m.append(f"{vw['bas']:%d.%m.%Y} dibinden beri alanların ortalama maliyeti {f(sn_fiyat(vw['deger']))}; fiyat bunun {'üstünde, o günden beri alan ortalama yatırımcı kârda' if a['fiyat'] >= vw['deger'] else 'altında, o günden beri alan ortalama yatırımcı zararda'}.")
        ekle("Hacim değerlendirmesi", m, f"CMF {s(hc['cmf'] or 0, 2)} · MFI {s(hc['mfi'] or 0, 0)}"
             + (" · yoğun işlem yerleri " + ", ".join(f(sn_fiyat(q)) for q in a["profil"]["hvn"][:3]) if a["profil"] and a["profil"]["hvn"] else "")
             + (" · az işlem görmüş yerler " + ", ".join(f(sn_fiyat(q)) for q in a["profil"]["lvn"][:3]) if a["profil"] and a["profil"]["lvn"] else ""))
    else:
        ekle("Hacim değerlendirmesi", "Hacim verisi yeterli değil; bu yüzden hacimden sonuç çıkarılmadı.")
    m = ["Satışın hızı kesiliyor ama alıcılar üstünlüğü henüz almadı." if mo["oy"] > .25 and mo["rsi"] < 50 else "Yükselişin hızı kesiliyor ama satıcılar da üstün değil." if mo["oy"] < -.25 and mo["rsi"] > 50
         else f"Hareketin gücü {'alıcılardan yana' if mo['oy'] > .25 else 'satıcılardan yana' if mo['oy'] < -.25 else 'dengede'} ve {mo['degisim']}."]
    if bollinger_soz(a):
        m.append("Son kapanış Bollinger bandının dışında; tek başına alım ya da satım nedeni değildir.")
    if mo["asiri"]:
        m.append(f"RSI {s(mo['rsi'], 0)}: {mo['asiri']}, tek başına alım ya da satım nedeni değil.")
    uy = mo["uyumsuzluk"]
    mh = max(2, pazar.hane(a["fiyat"]) + 1) if pazar.hane(a["fiyat"]) > 2 else 2      # küçük kripto fiyatında MACD "0,00" görünmesin
    if uy:
        m.append(f"{uy['tarih']:%d.%m} dönüşünde {uy['tur']} uyumsuzluk var: " + ("hareket sürüyor gibi görünse de gücü azalıyor." if not uy["gizli"] else ("ana yönün sürdüğünü düşündüren bir işaret." if uy["yon"] == o["ana"] else f"ana yöne ters, {'yukarı' if uy['yon'] > 0 else 'aşağı'} yönü düşündüren bir işaret." if o["ana"] else f"{'yukarı' if uy['yon'] > 0 else 'aşağı'} yönü düşündüren bir işaret.")) + " Bu işaret ölçümlerimizde kanıtlanmadı.")
    ekle("Momentum değerlendirmesi", m, f"RSI {s(mo['rsi'])} (ortalaması {s(mo['rsi_ort'])}) · MACD {s(mo['macd'], mh)} / {s(mo['macd_sinyal'], mh)}" + (f" · Stokastik {s(mo['stok'], 0)}" if mo["stok"] is not None else "") + (f" · 10 günlük değişim {y(mo['roc10'], 1, True)}" if mo["roc10"] is not None else ""))
    fr = a["formasyon"][:2]
    ekle("Formasyonlar", [f"{q['ad'].capitalize()} {q['durum']}" + (f"; belirleyici fiyat {f(sn_fiyat(q['boyun']))}" if q["boyun"] else "") + (f", geometrik hedefi {f(sn_fiyat(q['hedef']))}" + (" zaten görüldü, yani bu formasyonun söyleyeceği kalmadı" if q["hedef_goruldu"] else "") if q["hedef"] and q["hedef"] > 0 else "") + "." for q in fr]
         + ["Formasyonların tek başına kazandırdığını ölçümlerimizde göremedik."] if fr else "Kurallara tam uyan bir formasyon yok; zorlama etiket koymuyorum.")
    lk, m = a["likidite"], []
    m += [f"{f(q['fiyat'])} civarında {q['adet']} eşit tepe var; üstünde bekleyen emirler olabilir." for q in lk["ust"][:1]] + [f"{f(q['fiyat'])} civarında {q['adet']} eşit dip var; altında zarar kes emirleri birikmiş olabilir." for q in lk["alt"][:1]]
    if lk["supurme"]:
        q = lk["supurme"]
        m.append(f"{q['tarih']:%d.%m} günü {f(q['fiyat'])} {'altına' if q['yon'] > 0 else 'üstüne'} sarkıp geri döndü; olası bir likidite alımı.")
    if a["smc"]:
        m.append(f"Fiyat son 60 günlük aralığın {a['smc']['yer_ad']}.")
        if a["smc"]["itki"]:
            m.append("Son mum sert bir itki: tek günde olağanın çok üstünde yol alındı.")
        if a["smc"]["fvg"]:
            q = a["smc"]["fvg"][0]
            m.append(f"En yakın fiyat boşluğu (FVG: hızlı geçilmiş, az işlem görmüş yer) {f(sn_fiyat(q['alt']))}–{f(sn_fiyat(q['ust']))}; fiyat bazen bu boşlukları doldurmaya döner.")
    ekle("Likidite bölgeleri", m, "Yalnız fiyat ve hacimden tahmindir; gerçek emirlerin yeri bilinmez.")
    dl, ana = z["dilimler"], a["okuma"]["ana"]
    ters = f"Buradaki büyük resim aylık ve haftalık ortalamalardan okunur ve {YON[z['ust']]}; karardaki ana yön 50 ve 200 günlük ortalamadan gelir ve {YON[ana]}. Yeni alımda ana yön esastır." if z["ust"] * ana < 0 else ""
    ekle("Zaman dilimleri arasındaki uyum", [z["cumle"], ters, z["ayrim"] or ""], " · ".join(f"{DILIM_AD[k]} {YON[v['yon']]}" for k, v in dl.items() if v))
    kr, ck, asg = sn["kirilim"], sn["cekilme"], sn["asagi"]
    ekle("Olumlu senaryo (kırılım)", _uzak_notu(a, "Bu bir alım planı değil, izleme yeridir") + _plan_metni(kr, a) if kr else ("Üstte kayıtlı direnç yok; kırılım" if not a["seviyeler"]["direnc"] else "Üstteki dirence göre kırılım") + " planı kurulamaz, geri çekilme beklenir.")
    if asg:
        ekle("Olumsuz senaryo", [f"İlk izlenecek ara destek {bolge(asg['ara'])}; altında kapanış, asıl desteğe kadar yol açar." if asg["ara"] else "",
                                 f"{f(asg['bolge']['alt'])} altına sarkma {'ikinci' if asg['ara'] else 'ilk'} uyarıdır; {f(asg['kayip'])} altında günlük kapanış {bolge(asg['bolge'])} desteğinin kaybedildiği anlamına gelir."
                                 if asg["kayip"] < asg["bolge"]["alt"] else f"{f(asg['kayip'])} altında günlük kapanış {bolge(asg['bolge'])} desteğinin kaybedildiği anlamına gelir.",
                                 f"Sonraki destek {bolge(asg['sonraki'])} ({y(asg['sonraki']['uzaklik'], 1, True)})." if asg["sonraki"] else "Altında yakın destek yok.", "Elinde varsa bu kapanış, pozisyonu gözden geçirme yeridir."])
    else:
        ekle("Olumsuz senaryo", "Altta güçlü bir destek görünmüyor; düşüşte tutunacak yer belli değil.")
    ol = sn["once"]
    dr1, ds1 = next((b for b in sv["direnc"] if b["sinif"] >= 1), None), next((b for b in sv["destek"] if b["sinif"] >= 1), None)
    bk = [a["karar"]["neden"]] * a["anlam"]["durus"].startswith("uzak") + [m_ for k_, m_ in sn["bekle"] if k_ != "arada"]      # asıl neden önce yazılır
    ekle("Yatay senaryo", [f"Fiyat {bolge(ds1)} ile {bolge(dr1)} arasında kaldıkça yön çıkmaz; ortada işlem yapmanın getirisi riskine değmez." if dr1 and ds1 else "Net bir aralık yok.",
                           f"Bugün işlem yapmamak için neden: {'; '.join(bk)}." if bk else "",
                           f"Yalnız uzaklıklara bakan geçmiş tabloya göre 20 gün içinde önce {f(ol['ust_fiyat'])} görülme payı {y(ol['ust'])}, önce {f(ol['alt_fiyat'])} görülme payı {y(ol['alt'])}" + (f", ikisine de değmeme payı {y(ol['hic'])}." if ol["hic"] >= .01 else ".") if ol else "",
                           f"Bu hissenin 20 günlük olağan hareket alanı {f(sn_fiyat(a['bant'][20][0]))}–{f(sn_fiyat(a['bant'][20][1]))}." if 20 in a["bant"] else ""],
         "Bu paylar yön üstünlüğü değildir; yakın olan seviyeye değmek daha kolaydır." if ol else "")
    ekle("İşlem fırsatları (geri çekilme)", _uzak_notu(a, "Şu an alım yok; hesap yalnız bilgi içindir") + _plan_metni(ck, a) if ck else "Altta alım için kullanılabilecek bir destek yok.")
    if sn.get("yakin"):
        ekle("Yakın geri çekilme planı", _yakin_metni(sn["yakin"], a), olasilik.yakin_sonuc())
    m = [f"Hissenin günlük olağan oynaması {y(oy['atr_yuzde'], 1)}."]
    if oy["anormal"]:
        m.append("Son gün olağanın çok üstünde oynadı; stop ve hedef uzaklıkları yanıltıcı olabilir.")
    elif oy["sikisma"]:
        m.append("Fiyat son günlerin dar alanından çıktı; dar alandan çıkışlar sert olabilir." if a["anlam"]["dar_cikis"] else "Fiyat dar bantta sıkışmış; kırılınca hareket sert olabilir.")
    il = a["islem"]
    if il["tavan"]:
        m.append(f"Günlük %10 sınırı yüzünden ertesi gün {f(il['taban'])} altı ve {f(il['tavan'])} üstü görülemez.")
    if il["kilit"]:
        m.append("Hisse tavanda kapandı: ertesi gün istediğin fiyattan alamayabilirsin." if il["kilit"] > 0 else "Hisse tabanda kapandı: satmak istesen alıcı bulamayabilirsin, stop çalışmayabilir.")
    if il["sig"]:
        m.append("Günlük işlem tutarı düşük; büyük emir fiyatı oynatır, stop kötü fiyattan gerçekleşebilir.")
    if a["risk"]:
        m.append(f"Kötü bir günde (yirmi günde bir) kayıp {y(abs(a['risk']['kotu_gun']), 1)} ya da fazla olmuş; son bir yıldaki en derin geri çekilme {y(abs(a['risk']['dusus']))}.")
    p = next(iter(a["anlam"]["planlar"]), None)                                  # UZAK DUR'da plan, dolayısıyla lot da yoktur
    if p and (p["lot"] or p.get("lot_neden")):
        m.append(((f"{f(a['sermaye'])} TL sermayede işlem başına %1 risk kuralıyla {p['ad'].lower()} planında en çok {adet(p['lot'])} lot; stop çalışırsa kayıp yaklaşık {f(round(p['en_cok_kayip']))} TL." if p["lot"] else "") + lot_eki(p)).strip())
    ekle("Risk değerlendirmesi", m + [c for c in a["celiski"] if c != z["cumle"]][:2], "Fiyat stopun altında açılırsa kayıp daha büyük olur.")
    k, ge = a["karar"], a["gecersizlik"]
    son = {"AL": "Alım kuralının şartları tamam." if k["kanitli"] else "Karar gözlem.", "BEKLE": f"Karar bekle: {k['neden']}.", "UZAK DUR": f"Karar uzak dur: {k['neden']}." if k["etiket"] == "UZAK DUR" else f"Karar gözlem: {k['neden']}, yeni alım düşünülmez."}[k["karar"]] + (" " + k["not"] if k["not"] else "")
    ekle("Analistin nihai görüşü", [son, f"Yükseliş için eksik olan: {'; '.join(a['eksik'][:3])}." if a["eksik"] and k["karar"] != "AL" else "",
                                    f"Bu görüş {f(ge['fiyat'])} {'altında' if ge['yon'] < 0 else 'üstünde'} günlük kapanışla {ge['fiil']}" + (f"; {kalkar_soz(ge)}." if kalkar_soz(ge) else ".") if ge else ""], "Yatırım tavsiyesi değildir.")
    return out
